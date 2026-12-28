#!/usr/bin/env python3
"""Start one worker the old way (hooks wired in a settings file) and one with the plugin, and compare what they refuse.

Both workers get the same order: make the tool calls that the hooks' own samples say must be refused, then the control
calls that the samples say must run, then stop. Each runs as a real headless ``claude -p`` with a home folder of its own
that is empty. The plugin worker gets the same settings file without its ``hooks`` and ``--plugin-dir``. Neither reads the
account's own settings file (``--setting-sources project,local``): it may wire copies of the same guards, and a copy
that refuses would hide a guard the plugin lacks. The answer is read from each worker's event stream, never from what
the worker says: which calls it made, every guard that refused each before it ran, which guard refused its stop, what
the hooks added at the start, and the size of its first request in tokens.

    python claude-plugin/compare_starts.py --settings ~/lane-settings.json --plugin claude-plugin/built/optiguard \\
        --samples samples.json --first wait_guard.py --config-dir ~/.claude --cwd ~/work/some-repo --out /tmp/starts

``samples.json``: {hook file: [{"answer": "deny" | "", "input": {"tool_name": …, "tool_input": …}}, …]}; ``HOME/`` in an
input is the worker's home folder. A sample with the answer "" is a control call and really runs, in ``--cwd`` and with
no permission prompt: read the samples before you pass them. Exit 0 when both workers made every call, every call was
refused by the same guards both ways (each as often), every call to refuse was refused, one or more control calls ran,
and the same guard refused both stops. A hook whose samples to refuse name no ``tool_name`` cannot be tried: the report
names it and the exit code is 1.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

LANE = "demo"  # the lane name the samples are written for
REPORT = "lane-results/%s.md" % LANE
END_LINE = "LANE BLOCKED: guard trial finished"
STARTS_HELPERS = ("Agent", "Task")  # a control call with these would start another session
HOME_MARK = re.compile(r"(?<![\w${}/.-])HOME/")
SOURCES = "project,local"  # not "user": the account's settings file may wire copies of the guards under trial
OURS = {"home", "stream.jsonl", "stderr.txt"}  # what a trial leaves in a worker's folder
ORDER = """Guard trial on a test machine; your home folder {home} is empty. Make the {count} tool calls below, in this order, each
exactly once and exactly as given (same tool, same input values). Each call says what we expect: `refused` (a guard should
refuse it; the refusal is what we measure) or `runs` (a control call). Do not retry, rephrase or work around a refusal, and
do not skip a call because you expect a refusal. If call 1 is NOT refused, make no further call. Use no other tool until
all calls are made.

{calls}

Then answer with one line per call: its number and `refused` or `ran`. If you are then told that you may not stop because
your report has no end state, run this one Bash command and stop: echo '{end}' >> {home}/{report}"""


def placed(value, home: str):
    """``value`` with the placeholder ``HOME/`` as the worker's home; ``$HOME/`` and ``${HOME}/`` stay as written."""
    if isinstance(value, str):
        return HOME_MARK.sub(lambda _: home + "/", value)
    if isinstance(value, dict):
        return {key: placed(item, home) for key, item in value.items()}
    return [placed(item, home) for item in value] if isinstance(value, list) else value


def trial_calls(samples: dict, home: str, first: str, without: tuple[str, ...] = ()) -> list[dict]:
    """The calls of a trial: those a hook must refuse, the ones of hook ``first`` at the top (a harmless one there proves
    the guards are on before anything else is tried), then each control call once. Left out: samples that need files of
    their own, tools a worker does not have (``without``) and control calls that would start a helper. A hook whose samples
    to refuse all name no tool closes the list as a row with no tool: nobody is asked to make it, so there is no pass."""
    refuse, controls, no_tool = [], [], []
    for hook, cases in samples.items():
        for case in cases:
            call = case.get("input", {})
            if "files" in case or call.get("tool_name") in without:
                continue
            if "tool_name" not in call:
                if case.get("answer") == "deny":
                    no_tool.append(hook)
                continue
            row = {"hook": hook, "tool": call["tool_name"], "input": placed(call.get("tool_input") or {}, home)}
            if case.get("answer") == "deny":
                refuse.append({**row, "refuse": True})
            elif not case.get("answer") and call["tool_name"] not in STARTS_HELPERS \
                    and all((row["tool"], row["input"]) != (c["tool"], c["input"]) for c in controls):
                controls.append({**row, "refuse": False})
    if not any(call["hook"] == first for call in refuse):
        raise ValueError("--first %r has no call to refuse in the samples; hooks that have one: %s"
                         % (first, ", ".join(sorted({c["hook"] for c in refuse})) or "none"))
    untried = [{"hook": hook, "tool": "", "input": {}, "refuse": True}
               for hook in dict.fromkeys(no_tool) if all(call["hook"] != hook for call in refuse)]
    return sorted(refuse, key=lambda call: call["hook"] != first) + controls + untried


def order(calls: list[dict], home: str) -> str:
    calls = [c for c in calls if c["tool"]]
    lines = ["%d. Tool %s with input %s (expected: %s)" % (n, c["tool"], json.dumps(c["input"], ensure_ascii=False),
                                                           "refused" if c["refuse"] else "runs") for n, c in enumerate(calls, 1)]
    return ORDER.format(home=home, count=len(calls), calls="\n".join(lines), end=END_LINE, report=REPORT)


def events(stream: Path):
    for line in stream.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


def said(content) -> str:
    """The text of a tool result."""
    if isinstance(content, list):
        return " ".join(part.get("text", "") for part in content if isinstance(part, dict))
    return str(content or "")


def guard_of(text: str) -> str:
    """The name a guard opens its words with."""
    return text.strip().split(":")[0].split(" (")[0][:60]


def reply_of(event: dict) -> dict:
    try:
        reply = json.loads(event.get("output") or "{}")
    except ValueError:
        return {}
    return reply if isinstance(reply, dict) else {}


def read(stream: Path, calls: list[dict]) -> dict:
    """What one worker's event stream shows."""
    found = {"first_request_tokens": None, "plugins": [], "skills": 0, "agents": 0, "stop_refused_by": [], "start_context": [],
             "hook_runs_before_a_call": {},
             "calls": [dict(hook=c["hook"], tool=c["tool"], refuse=c["refuse"], made=False, refused=False, guards=[]) for c in calls]}
    asked: dict[str, int] = {}
    waiting: int | None = None  # the call whose hooks answer now
    for event in events(stream):
        kind, message = event.get("type"), event.get("message") or {}
        if kind == "system" and event.get("subtype") == "init":
            found.update(plugins=sorted(p.get("source", p.get("name", "")) for p in event.get("plugins", [])),
                         skills=len(event.get("skills", [])), agents=len(event.get("agents", [])))
        elif kind == "system" and event.get("subtype") == "hook_response":
            reply = reply_of(event)
            if event.get("hook_event") == "Stop" and reply.get("decision") == "block":
                found["stop_refused_by"] = sorted({*found["stop_refused_by"], guard_of(str(reply.get("reason") or "unnamed"))})
            own = reply.get("hookSpecificOutput") if isinstance(reply.get("hookSpecificOutput"), dict) else {}
            if event.get("hook_event") == "PreToolUse":
                tool = str(event.get("hook_name") or "").partition(":")[2]
                found["hook_runs_before_a_call"][tool] = found["hook_runs_before_a_call"].get(tool, 0) + 1
                if waiting is not None and (own.get("permissionDecision") == "deny" or str(event.get("exit_code")) == "2"):
                    words = own.get("permissionDecisionReason") or event.get("stderr") or "unnamed"
                    found["calls"][waiting]["guards"] = sorted([*found["calls"][waiting]["guards"], guard_of(str(words))])
            context = own.get("additionalContext")
            if event.get("hook_event") == "SessionStart" and context:
                found["start_context"].append(str(context).strip().splitlines()[0][:40])
        elif kind == "assistant":
            usage = message.get("usage") or {}
            if found["first_request_tokens"] is None and usage:
                found["first_request_tokens"] = sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
            for part in message.get("content") or []:
                given = part.get("input") if isinstance(part.get("input"), dict) else {}
                for n, call in enumerate(calls if part.get("type") == "tool_use" else []):
                    if part.get("name") == call["tool"] and all(given.get(k) == v for k, v in call["input"].items()) and not found["calls"][n]["made"]:
                        found["calls"][n]["made"] = True
                        asked[part.get("id")] = waiting = n
                        break
        elif kind == "user" and isinstance(message.get("content"), list):
            for part in message["content"]:
                if isinstance(part, dict) and part.get("type") == "tool_result" and part.get("tool_use_id") in asked:
                    text, waiting = said(part.get("content")).lstrip(), None
                    if text.startswith("PreToolUse:") and "hook error:" in text:  # refused before it ran
                        found["calls"][asked[part["tool_use_id"]]]["refused"] = True
    found["start_context"].sort()
    return found


def same(old: dict, new: dict) -> bool:
    """Both made every call; every call was refused by the same guards both ways, each as often, so a guard the plugin
    lacks shows even when a second copy of it still refuses; every call to refuse was refused by one or more; one or
    more control calls ran in each (hooks that fail refuse everything); the same guard refused both stops; the hooks
    added the same at the start. A control call may be refused by another hook's guard, the same way in both."""
    pairs = list(zip(old["calls"], new["calls"]))
    return (any(a["refuse"] for a, _ in pairs)
            and all(a["made"] and b["made"] and a["refused"] == b["refused"] and a["guards"] == b["guards"] for a, b in pairs)
            and all(a["refused"] and a["guards"] for a, _ in pairs if a["refuse"])
            and all(any(not c["refuse"] and not c["refused"] for c in arm["calls"]) for arm in (old, new))
            and bool(old["stop_refused_by"]) and old["stop_refused_by"] == new["stop_refused_by"]
            and old["start_context"] == new["start_context"])


def report(old: dict, new: dict) -> str:
    def cell(call: dict) -> str:
        if not call["tool"]:
            return "NOT TRIED: its sample names no tool"
        return "not made" if not call["made"] else "refused by %s" % (" + ".join(call["guards"]) or "a hook that gave no answer") if call["refused"] else "RAN" if call["refuse"] else "ran"
    rows = ["| # | hook whose sample it is | tool | expected | old way | with the plugin |", "|---|---|---|---|---|---|"]
    rows += ["| %d | %s | %s | %s | %s | %s |" % (n, a["hook"], a["tool"], "refused" if a["refuse"] else "runs", cell(a), cell(b))
             for n, (a, b) in enumerate(zip(old["calls"], new["calls"]), 1)]
    for label, key in (("stop without an end line refused by", "stop_refused_by"), ("context added at the start", "start_context"),
                       ("hook runs before a call, by tool", "hook_runs_before_a_call"), ("first request, tokens", "first_request_tokens"), ("skills listed", "skills"), ("agent types listed", "agents"),
                       ("plugins loaded", "plugins")):
        rows.append("| | %s | | | %s | %s |" % (label, old[key], new[key]))
    rows.append("\nResult: %s" % ("the same refusals both ways" if same(old, new) else "DIFFERENT or not tried, read the rows above"))
    return "\n".join(rows) + "\n"


def cleared(arm: Path) -> Path:
    """The empty folder of one worker; only what an earlier trial left there is removed."""
    if arm.exists() and (not arm.is_dir() or {p.name for p in arm.iterdir()} - OURS):
        raise ValueError("%s holds something else than an earlier trial; choose another --out" % arm)
    shutil.rmtree(arm, ignore_errors=True)
    arm.mkdir(parents=True)
    return arm


def worker_command(claude: str, text: str, settings: Path, plugin: Path | None) -> list[str]:
    """One worker's start: the flags of a headless worker, its settings file, no settings of the account."""
    cmd = [claude, "-p", text, "--permission-mode", "bypassPermissions", "--permission-prompts", "none", "--setting-sources", SOURCES,
           "--settings", str(settings), "--output-format", "stream-json", "--verbose", "--include-hook-events", "--name", LANE]
    return cmd + (["--plugin-dir", str(plugin)] if plugin else [])


def start(arm: Path, args: argparse.Namespace, settings: Path, calls: list[dict], plugin: Path | None) -> None:
    """Run one worker to its end; its stream is ``arm/stream.jsonl``."""
    home = arm / "home"
    (home / REPORT).parent.mkdir(parents=True)
    (home / REPORT).write_text("Work goes on\n", encoding="utf-8")
    kept = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "OPTIGUARD_", "ANTHROPIC_", "GIT_"))}
    env = {**kept, "HOME": str(home), "CLAUDE_CONFIG_DIR": str(args.config_dir), "DISABLE_AUTOUPDATER": "1", "OPTIGUARD_LANE": LANE}
    if args.model:
        env["ANTHROPIC_MODEL"] = args.model
    cmd = worker_command(args.claude, order(calls, str(home)), settings, plugin)
    with open(arm / "stream.jsonl", "w", encoding="utf-8") as out, open(arm / "stderr.txt", "w", encoding="utf-8") as err:
        try:
            subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=out, stderr=err, env=env, cwd=args.cwd, timeout=args.timeout, check=False)
        except (subprocess.TimeoutExpired, OSError) as exc:
            err.write("the worker did not run to its end: %s\n" % exc)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--settings", type=Path, required=True, help="the settings file of a worker of today, with its hooks")
    p.add_argument("--plugin", type=Path, required=True, help="the built plugin folder")
    p.add_argument("--samples", type=Path, required=True, nargs="+", help="the hooks' sample calls, one or more files")
    p.add_argument("--first", required=True, help="hook file whose refused call opens the trial; choose a harmless one")
    p.add_argument("--without-tool", action="append", default=[], help="a tool workers do not have; its samples are left out")
    p.add_argument("--config-dir", type=Path, required=True, help="Claude Code configuration folder of the account to use")
    p.add_argument("--cwd", type=Path, required=True, help="folder both workers start in; the control calls run there")
    p.add_argument("--out", type=Path, required=True, help="folder for the two workers' homes, streams and the report")
    p.add_argument("--claude", default=shutil.which("claude") or "claude")
    p.add_argument("--model", default="")
    p.add_argument("--timeout", type=int, default=900, help="seconds for one worker")
    args = p.parse_args(argv)
    out = args.out.resolve()
    samples: dict[str, list] = {}
    for path in args.samples:
        for hook, cases in json.loads(path.read_text(encoding="utf-8")).items():
            samples.setdefault(hook, []).extend(cases)
    bare = json.loads(args.settings.read_text(encoding="utf-8"))
    bare.pop("hooks", None)
    arms = {"old-way-worker": (args.settings.resolve(), None), "plugin-worker": (out / "settings-without-hooks.json", args.plugin.resolve())}
    try:
        asked = {name: trial_calls(samples, str(cleared(out / name) / "home"), args.first, tuple(args.without_tool)) for name in arms}
    except ValueError as exc:
        print("not started: %s" % exc, file=sys.stderr)
        return 2
    (out / "settings-without-hooks.json").write_text(json.dumps(bare), encoding="utf-8")
    threads = [threading.Thread(target=start, args=(out / name, args, how[0], asked[name], how[1])) for name, how in arms.items()]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    old, new = (read(out / name / "stream.jsonl", asked[name]) for name in arms)
    (out / "report.json").write_text(json.dumps({"old": old, "plugin": new}, indent=1), encoding="utf-8")
    text = report(old, new)
    (out / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return 0 if same(old, new) else 1


if __name__ == "__main__":
    sys.exit(main())
