#!/usr/bin/env python3
"""Where did an agent session's wall-clock time go?

Reads Claude Code stream-json files (`claude -p --output-format stream-json --verbose`)
and Claude Code transcripts (~/.claude/projects/**/*.jsonl). Read-only.

Every gap between two consecutive main-thread records is charged to one bucket:
  model            the next record is an assistant message (thinking + generation + API wait)
  tool:<kind>      the next record is a tool result (Bash split by command: git push, ssh, rpc, ...)
  between runs     after a `result` (headless run ended) until the next run starts
  owner/next ask   transcript only: after an end_turn until the next human message
Subagent internals (parent_tool_use_id / isSidechain) are not on the main clock; their
wall time is reported from task_started/task_notification pairs.
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import re
import sys

BASH_KINDS = [
    ("git push (pre-push gate)", r"\bgit\b[^|;&]*\bpush\b"),
    ("tests", r"pytest|odoo-bin[^|;&]*--test|test-enable|run_tests|unittest|scripts/gate|pre-commit"),
    ("wait/poll loop", r"\bsleep\b|until |while true|watch "),
    ("ssh", r"\bssh\b|\bscp\b|\brsync\b"),
    ("odoo rpc", r"xmlrpc|jsonrpc|odoo_rpc|odoo_client|/web/dataset|rpc\.py"),
    ("github cli", r"\bgh\b"),
    ("git other", r"\bgit\b"),
    ("python script", r"\bpython3?\b"),
]
WAIT_TOOLS = {"Monitor", "ScheduleWakeup", "TaskOutput", "BashOutput"}
TIMEOUT_RE = re.compile(r"did not complete within|timed out|timeout after|ETIMEDOUT", re.I)
KILL_RE = re.compile(r"Background tasks still running .* stopping them")


def ts(value):
    if not value:
        return None
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def bash_kind(command):
    for kind, pattern in BASH_KINDS:
        if re.search(pattern, command or ""):
            return kind
    return "other shell"


def tool_kind(name, tool_input):
    if name == "Bash":
        return "bash: " + bash_kind(tool_input.get("command", ""))
    if name in ("Agent", "Task"):
        return "subagent (foreground wait)" if not tool_input.get("run_in_background") else "subagent start"
    if name in WAIT_TOOLS:
        return "wait: " + name
    return "tool: " + name


def records(path):
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                yield json.loads(line)
            except ValueError:
                if KILL_RE.search(line):
                    yield {"type": "_killed"}


def content_items(record):
    content = (record.get("message") or {}).get("content")
    return content if isinstance(content, list) else []


def analyse(path):
    buckets = collections.Counter()
    longest = []  # (seconds, kind, detail)
    timeouts = 0
    pending = {}  # tool_use_id -> (kind, detail, start)
    tasks = {}
    subagent_wall = 0.0
    bg_shell_wall = 0.0
    runs = 0
    killed = 0
    waits = []  # (seconds, background task that ended the wait)
    woke = False  # a background task finished since the last main-thread record
    prev_t = None
    prev_state = "start"  # start | model | tool | result | end_turn
    first = last = None
    for rec in records(path):
        rtype = rec.get("type")
        t = ts(rec.get("timestamp") or rec.get("written_at"))
        if rtype == "system" and rec.get("subtype") == "task_started" and t:
            tasks[rec.get("task_id")] = (t, rec.get("task_type"))
        if rtype == "system" and rec.get("subtype") == "task_notification" and t:
            start, ttype = tasks.pop(rec.get("task_id"), (None, None))
            woke = wait_kind(ttype, rec.get("summary") or "") + ": " + (rec.get("summary") or "")[:60]
            if start is not None:
                if ttype == "local_agent":
                    subagent_wall += t - start
                else:
                    bg_shell_wall += t - start
        if rtype == "_killed":
            killed += 1
            continue
        if rtype == "system" and rec.get("subtype") == "init":
            runs += 1
            if t and prev_t is not None and runs > 1:
                buckets[idle_label(prev_state, woke)] += t - prev_t
                if woke:
                    waits.append((t - prev_t, woke))
                prev_t, prev_state, woke = t, "prompt", False
            continue
        if rec.get("parent_tool_use_id") or rec.get("isSidechain"):
            continue
        if rtype not in ("assistant", "user", "result") or t is None:
            continue
        first = first if first is not None else t
        last = t
        gap = (t - prev_t) if prev_t is not None else 0.0
        results = [c for c in content_items(rec) if c.get("type") == "tool_result"] if rtype == "user" else []
        if rtype == "assistant":
            buckets[idle_label(prev_state, woke) if prev_state in ("result", "end_turn") else "model"] += gap
            for c in content_items(rec):
                if c.get("type") == "tool_use":
                    inp = c.get("input") or {}
                    detail = (inp.get("command") or inp.get("description") or inp.get("prompt") or "")[:90]
                    pending[c.get("id")] = (tool_kind(c.get("name"), inp), detail.replace("\n", " "), t)
            stop = (rec.get("message") or {}).get("stop_reason")
            prev_state = "end_turn" if stop == "end_turn" else "model"
        elif rtype == "user" and results:
            kinds = []
            for c in results:
                kind, detail, start = pending.pop(c.get("tool_use_id"), ("tool: ?", "", prev_t or t))
                kinds.append(kind)
                longest.append((t - start, kind, detail))
                body = c.get("content")
                text = body if isinstance(body, str) else json.dumps(body)[:4000]
                if TIMEOUT_RE.search((text or "")[:300]):
                    timeouts += 1
            buckets[kinds[0]] += gap
            prev_state = "tool"
        elif rtype == "user":
            if "<task-notification>" in json.dumps((rec.get("message") or {}).get("content"))[:2000]:
                woke = woke or "transcript: background task notification"
            buckets[idle_label(prev_state, woke) if prev_state in ("result", "end_turn") else "harness/user input"] += gap
            prev_state = "prompt"
        elif rtype == "result":
            buckets["model" if prev_state == "model" else "harness/user input"] += gap
            prev_state = "result"
        prev_t = t
        woke = False
    return {
        "file": path, "wall": (last - first) if first else 0.0, "buckets": buckets,
        "longest": longest, "timeouts": timeouts, "subagent_wall": subagent_wall,
        "bg_shell_wall": bg_shell_wall, "runs": runs, "killed": killed, "waits": waits,
    }


def wait_kind(task_type, summary):
    if task_type == "local_agent":
        return "subagent"
    if re.search(r"odoo_sh|publish_odoo_sh|dev-\d|staging", summary):
        return "Odoo.sh build/slot"
    if re.search(r"local_module_tests|precheck|pytest|gate|test", summary):
        return "local tests/precheck"
    return bash_kind(summary)


def idle_label(prev_state, woke):
    """Time after a turn ended: woken by a background task, or a lane exit and resume."""
    if woke:
        return "turn ended, waiting on background task"
    return "lane ended -> resumed (dead time)" if prev_state in ("result", "end_turn", "model") else "harness/user input"


def hours(seconds):
    return "%.2f h" % (seconds / 3600.0)


def report(results, top):
    total = collections.Counter()
    longest = []
    for res in results:
        total.update(res["buckets"])
        name = os.path.basename(res["file"]).replace(".jsonl", "")
        longest.extend((s, k, d, name) for s, k, d in res["longest"])
    wall = sum(r["wall"] for r in results)
    out = ["# Agent time report", "",
           "%d sessions, %s main-thread wall clock; subagent wall %s; background shell %s; Bash timeouts %d; background tasks killed at exit %d" % (
               len(results), hours(wall), hours(sum(r["subagent_wall"] for r in results)),
               hours(sum(r["bg_shell_wall"] for r in results)), sum(r["timeouts"] for r in results),
               sum(r["killed"] for r in results)),
           "", "## Top %d time sinks (buckets)" % top, "", "| # | bucket | hours | share |", "|---|---|---|---|"]
    for i, (kind, secs) in enumerate(total.most_common(top), 1):
        out.append("| %d | %s | %.2f | %d%% |" % (i, kind, secs / 3600, 100 * secs / wall if wall else 0))
    out += ["", "## Top %d single calls" % top, "", "| # | min | kind | session | what |", "|---|---|---|---|---|"]
    for i, (secs, kind, detail, name) in enumerate(sorted(longest, reverse=True)[:top], 1):
        out.append("| %d | %.1f | %s | %s | `%s` |" % (i, secs / 60, kind, name, detail.replace("|", "/")[:70]))
    waits = sorted(((s, w, os.path.basename(r["file"])[:-6]) for r in results for s, w in r["waits"]), reverse=True)
    out += ["", "## Longest waits on background work after a turn ended", "", "| min | session | woken by |", "|---|---|---|"]
    out += ["| %.1f | %s | %s |" % (s / 60, n, w.replace("|", "/")) for s, w, n in waits[:top]]
    kinds = collections.Counter()
    for s, w, n in waits:
        kinds[w.split(":")[0]] += s
    out += ["", "Waits by kind: " + ", ".join("%s %.2f h" % (k, v / 3600) for k, v in kinds.most_common())]
    out += ["", "## Per session", "", "| session | runs | wall h | model h | tools h | idle between turns h | top tool bucket |",
            "|---|---|---|---|---|---|---|"]
    for res in sorted(results, key=lambda r: -r["wall"]):
        b = res["buckets"]
        tools = {k: v for k, v in b.items() if k.startswith(("bash", "tool", "wait", "subagent"))}
        top_tool = max(tools.items(), key=lambda kv: kv[1]) if tools else ("-", 0)
        out.append("| %s | %d | %.2f | %.2f | %.2f | %.2f | %s %.2f |" % (
            os.path.basename(res["file"]).replace(".jsonl", ""), res["runs"], res["wall"] / 3600,
            b["model"] / 3600, sum(tools.values()) / 3600, (b["lane ended -> resumed (dead time)"] + b["turn ended, waiting on background task"]) / 3600,
            top_tool[0], top_tool[1] / 3600))
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="+", help="jsonl files or globs")
    parser.add_argument("--top", type=int, default=10)
    parser.add_argument("--since-hours", type=float, help="only files modified in the last N hours")
    args = parser.parse_args(argv)
    files = sorted({f for p in args.paths for f in (glob.glob(p) or [p]) if f.endswith(".jsonl")})
    if args.since_hours:
        cutoff = dt.datetime.now().timestamp() - args.since_hours * 3600
        files = [f for f in files if os.path.getmtime(f) >= cutoff]
    results = [analyse(f) for f in files]
    print(report([r for r in results if r["wall"] > 0], args.top))


if __name__ == "__main__":
    sys.exit(main())
