#!/usr/bin/env python3
"""Turn a request file into a task card, or say everything that is missing.

    request_card.py new KIND                    empty request file for this kind
    request_card.py check FILE                  list what is missing (exit 1) or say it is complete
    request_card.py card FILE [--template T]    print the card; nothing is printed while something is missing
    request_card.py ready FILE --by WHO --verdict pass|fail --note TEXT
    request_card.py done FILE --by WHO --built-by WHO --proof 1=LINK ... --first-use LINK

Only `ready` and `done` write, and only to FILE. Exit codes: 0 done, 1 refused, 2 the file cannot be read.
The program checks that facts are present and have the right shape. Whether they are true, the reader decides.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

REFERENCES = Path(__file__).resolve().parents[1] / "references"
LISTS = json.loads((REFERENCES / "lists.json").read_text(encoding="utf-8"))
LINK = re.compile(r"https?://\w[\w-]*(\.\w[\w-]*)+(:\d+)?([/?#][^\s<>\"]*)?$")
TIME = re.compile(r"(\d{4}-\d{2}-\d{2})(?:[ T](\d{1,2})(:\d{2}\S*))?$")
FIELD = re.compile(r"\{\{\s*(.*?)\s*\}\}")
EMPTY = {"", "-", "?", "tbd", "todo", "n/a", "not known", "unknown", "to be filled in", "do uzupełnienia"}
SECTIONS = {
    "source": ("words", "channel", "said_by", "when", "link"),
    "already": ("searched", "existing_card", "process_page", "process_says", "production_says", "read_at"),
    "card": ("title", "who", "today", "change", "proof", "department", "step", "risk", "undo", "estimate"),
}
CRITERIA = (1, 3)
OPTIONS = (2, 4)


def blank(kind: str) -> dict:
    """An empty request file: every key the check asks for."""
    row = {"name": "", "link": "", "today": "", "after": ""}
    file = {name: dict.fromkeys(keys, "") for name, keys in SECTIONS.items()}
    file["card"] |= {"actual": "", "due": "", "not_covered": [], "done_when": [{"result": "", "check": ""}]}
    return {
        "author": "",
        "kind": kind,
        **file,
        "questions": [{"question": "", "options": ["", ""], "changes": "", "asked": "", "answer": "", "answered_by": ""}],
        "assumed": [],
        "analysis": {
            "example": {"record": "", "link": "", "shows": "", "read_at": ""},
            "cause": "",
            "native_has": "",
            "native_missing": "",
            "touches": {name: [dict(row)] for name in LISTS["touches"]},
            "extra": dict.fromkeys(LISTS["kinds"][kind]["extra"], ""),
        },
        "blocked_by": [],
    }


def text(value: object) -> str:
    """The value as one line; a placeholder counts as empty."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(value)
    line = " ".join(value.split()) if isinstance(value, str) else ""
    return "" if line.casefold().rstrip(".") in EMPTY else line


def section(file: dict, name: str) -> dict:
    value = file.get(name)
    return value if isinstance(value, dict) else {}


def rows(value: object) -> list[dict]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def moment(value: object) -> datetime.datetime | None:
    """The time written there, or None when it is not a real one."""
    found = TIME.match(text(value))
    try:
        return datetime.datetime.fromisoformat(f"{found[1]} {found[2].zfill(2)}{found[3]}" if found[2] else found[1]).astimezone() if found else None
    except ValueError:
        return None


def source_gaps(file: dict) -> list[str]:
    source = section(file, "source")
    gaps = [f"source: {key}" for key in SECTIONS["source"] if not text(source.get(key))]
    if text(source.get("link")) and not LINK.match(text(source["link"])):
        gaps.append("source: link is not an address")
    if text(source.get("when")) and not moment(source["when"]):
        gaps.append("source: when is a date, YYYY-MM-DD, with or without HH:MM")
    if text(source.get("channel")) and source["channel"] not in LISTS["channels"]:
        gaps.append("source: channel is one of " + ", ".join(LISTS["channels"]))
    return gaps


def kind_gaps(file: dict) -> list[str]:
    kind = text(file.get("kind"))
    if kind in LISTS["no_card"]:
        return [f"kind: {kind} gets no card: {LISTS['no_card'][kind]}"]
    return [] if kind in LISTS["kinds"] else ["kind: one of " + ", ".join(LISTS["kinds"])]


def already_gaps(file: dict) -> list[str]:
    already = section(file, "already")
    gaps = [f"already answered: {key}" for key in SECTIONS["already"] if not text(already.get(key))]
    if text(already.get("read_at")) and not moment(already["read_at"]):
        gaps.append("already answered: read_at is a date, YYYY-MM-DD, with or without HH:MM")
    existing = text(already.get("existing_card"))
    if existing and existing != "none" and not LINK.match(existing):
        gaps.append("already answered: existing_card is an address or none")
    if text(already.get("process_page")) and not LINK.match(text(already["process_page"])):
        gaps.append("already answered: process_page is not an address")
    return gaps


def question_gaps(file: dict) -> list[str]:
    asked = file.get("questions")
    if not isinstance(asked, list):
        return ["questions: a list, empty when nothing had to be asked"]
    gaps = []
    for number, row in enumerate(asked, 1):
        if not isinstance(row, dict):
            gaps.append(f"question {number}: not a question")
            continue
        gaps += [f"question {number}: {key}" for key in ("question", "changes") if not text(row.get(key))]
        options = row.get("options") if isinstance(row.get("options"), list) else []
        if not OPTIONS[0] <= len(options) <= OPTIONS[1] or not all(text(option) for option in options):
            gaps.append(f"question {number}: {OPTIONS[0]}-{OPTIONS[1]} options, the recommendation first")
        if not text(row.get("answer")) or not text(row.get("answered_by")):
            gaps.append(f"question {number}: no answer yet")
    if len({text(row.get("asked")) for row in rows(asked)}) > 1:
        gaps.append("questions: all are asked at once, with one time in asked")
    elif rows(asked) and not moment(rows(asked)[0].get("asked")):
        gaps.append("questions: asked is a date, YYYY-MM-DD, with or without HH:MM")
    return gaps + sentences_gaps(file, "assumed")


def sentences_gaps(holder: dict, key: str) -> list[str]:
    """An optional list; a plain text there would be lost without a word."""
    value = holder.get(key) or []
    good = isinstance(value, list) and all(isinstance(line, str) and text(line) for line in value)
    return [] if good else [f"{key}: a list of sentences"]


def analysis_gaps(file: dict) -> list[str]:
    analysis = section(file, "analysis")
    example = section(analysis, "example")
    gaps = [f"analysis: example, {key}" for key in ("record", "link", "shows", "read_at") if not text(example.get(key))]
    if text(example.get("link")) and not LINK.match(text(example["link"])):
        gaps.append("analysis: example, link is not an address")
    gaps += [f"analysis: {key}" for key in ("cause", "native_has", "native_missing") if not text(analysis.get(key))]
    touches = section(analysis, "touches")
    for name in LISTS["touches"]:
        value = touches.get(name)
        if text(value):  # a reason why nothing changes here
            continue
        if not rows(value):
            gaps.append(f"analysis: {name}, today and after, or why nothing changes")
        elif len(rows(value)) < len(value):
            gaps.append(f"analysis: {name}, a row is not a row with name, today and after")
        for row in rows(value):
            missing = [key for key in ("name", "today", "after") if not text(row.get(key))]
            if missing:
                gaps.append(f"analysis: {name}, {', '.join(missing)}")
            if text(row.get("link")) and not LINK.match(text(row["link"])):
                gaps.append(f"analysis: {name}, link is not an address")
    if not any(rows(touches.get(name)) for name in LISTS["touches"]):
        gaps.append("analysis: nothing changes on screens, in data, connections or for people, so there is nothing to build")
    extra = section(analysis, "extra")
    gaps += [f"analysis: {key} has no link" for key in LISTS["linked"] if text(extra.get(key)) and not re.search(r"https?://\w", text(extra[key]))]
    wanted = LISTS["kinds"].get(text(file.get("kind")), {}).get("extra", {})
    return gaps + [f"analysis: {key} ({what})" for key, what in wanted.items() if not text(extra.get(key))]


def card_gaps(file: dict) -> list[str]:
    card = section(file, "card")
    gaps = [f"card: {key}" for key in SECTIONS["card"] if not text(card.get(key))]
    if text(card.get("risk")) and card["risk"] not in LISTS["risk"]:
        gaps.append("card: risk is one of " + ", ".join(LISTS["risk"]))
    given = card.get("done_when")
    criteria = given if isinstance(given, list) else []
    if not CRITERIA[0] <= len(criteria) <= CRITERIA[1]:
        gaps.append(f"card: {CRITERIA[0]}-{CRITERIA[1]} points in done_when; more means two cards")
    for number, row in enumerate(criteria, 1):
        if not isinstance(row, dict):
            gaps.append(f"card: done_when {number}: not a point with a result and a check")
            continue
        gaps += [f"card: done_when {number}, {key}" for key in ("result", "check") if not text(row.get(key))]
    gaps += [f"card: {line.replace(':', ' is', 1)}" for line in sentences_gaps(card, "not_covered")]
    return gaps + ([] if text(file.get("author")) else ["author: who wrote this file"])


def clock_gaps(file: dict) -> list[str]:
    """A time nobody can have read yet was guessed, not read from the clock."""
    times = [section(file, "source").get("when"), section(file, "already").get("read_at"),
             section(section(file, "analysis"), "example").get("read_at"), *(row.get("asked") for row in rows(file.get("questions")))]
    return [f"later than the clock: {text(time)}" for time in times if moment(time) and moment(time) > datetime.datetime.now().astimezone()]


def verdict_gaps(file: dict) -> list[str]:
    """`ready` and `done` are written by this program only."""
    done = file.get("done", {})
    wrong = [name for name in ("ready", "done") if not isinstance(file.get(name, {}), dict)]
    if isinstance(done, dict) and not isinstance(done.get("proofs", {}), dict):
        wrong.append("done")
    if section(file, "ready").get("verdict") == "pass" and not {"by", "at"} <= set(file["ready"]):
        wrong.append("ready")
    return [f"{name}: written by hand; delete it and use the command" for name in wrong]


def top_gaps(file: dict) -> list[str]:
    """The top is one phone screen for a person: short, and without words that only agents understand."""
    example = section(section(file, "analysis"), "example")
    top, record = {**section(file, "card"), "shows": example.get("shows"), "record": example.get("record")}, text(example.get("record"))
    gaps = []
    for key, limit in LISTS["top"]["limits"].items():
        line = text(top.get(key))
        if len(line) > limit:
            gaps.append(f"top: {key} has {len(line)} characters, at most {limit}")
        if record and key != "record":  # the record's own number is the one code a person can look up
            line = re.sub(rf"(?<![\w:]){re.escape(record)}(?![\w:])", "", line)
        gaps += [f"top: {key}, {what}: {match[0]}" for what, pattern in LISTS["top"]["forbidden"].items()
                 if (key, what) != ("record", "an internal number") for match in re.finditer(pattern, line)]
    return gaps


def gaps(file: dict) -> list[str]:
    """Everything that is missing, in the order of the steps."""
    found = source_gaps(file) + kind_gaps(file)
    if text(file.get("kind")) in LISTS["no_card"]:
        return found
    found += already_gaps(file) + question_gaps(file) + analysis_gaps(file) + card_gaps(file) + top_gaps(file) + clock_gaps(file) + verdict_gaps(file)
    blocked = file.get("blocked_by")
    return found + ([f"blocked by {card}" for card in blocked] if isinstance(blocked, list) else ["blocked_by: a list, empty when nothing comes first"])


def link(name: object, address: object) -> str:
    name, address = text(name), text(address)
    return f"[{name}]({address})" if address else name


def bullets(value: object, before: str = "") -> str:
    return "\n".join(f"- {before}{text(line)}" for line in value if text(line)) if isinstance(value, list) else ""


def cell(value: object) -> str:
    return text(value).replace("|", "\\|")


def touches_text(analysis: dict) -> str:
    parts = []
    for key, name in LISTS["touches"].items():
        value = analysis["touches"][key]
        if text(value):
            parts.append(f"**{name}:** no change, {text(value)}")
            continue
        lines = [f"| {cell(link(row['name'], row.get('link')))} | {cell(row['today'])} | {cell(row['after'])} |" for row in rows(value)]
        parts.append("\n".join([f"| {name} | Today | After |", "|---|---|---|", *lines]))
    return "\n\n".join(parts)


def questions_text(file: dict) -> str:
    asked = [f"- {text(row['question'])} **{text(row['answer'])}** ({text(row['answered_by'])}). "
             f"Offered: {' / '.join(text(option) for option in row['options'])}. It decides: {sentence(row['changes'])}" for row in file["questions"]]
    return "\n".join(line for line in (*asked, bullets(file.get("assumed"), "Assumed: ")) if line) or "Nothing had to be asked."


def start_text(file: dict) -> str:
    """What the program has checked, and the reader's verdict; nobody types this chapter."""
    ready = file.get("ready") or {}
    verdict = f"yes, {ready['by']}, {ready['at']}" if passed(file) else "not yet"
    answered = "Every question is answered" if file["questions"] else "Nothing is left to ask"
    return "\n".join([
        "- [x] The words, the example and the cause are linked and read",
        f"- [x] {answered}",
        "- [x] No open card has to come first",
        f"- [{'x' if passed(file) else ' '}] A reader who did not write the card says it can start: {verdict}",
    ])


def sentence(value: object) -> str:
    line = text(value)
    return line if line.endswith((".", "!", "?")) else line + "."


def done_text(file: dict) -> str:
    done = file.get("done") or {}
    if not passed(file) or done.get("card") != fingerprint(file):  # proofs of another text prove nothing here
        done = {}
    proofs = done.get("proofs", {})
    lines = []
    for number, row in enumerate(file["card"]["done_when"], 1):
        proof = proofs.get(str(number))
        end = f" Proof: {proof}" if proof else ""
        lines.append(f"{number}. [{'x' if proof else ' '}] {sentence(row['result'])} Check: {sentence(row['check'])}{end}")
    lines.append(f"\nFirst real use: {done.get('first_use') or 'not yet'}")
    return "\n".join(lines)


def card(file: dict, template: str) -> str:
    """The card's text; the caller has made sure that nothing is missing."""
    source, analysis, top = file["source"], file["analysis"], file["card"]
    kind, already = LISTS["kinds"][text(file["kind"])], file["already"]
    example = analysis["example"]
    values = {key: text(top.get(key)) or "not set" for key in (*SECTIONS["card"], "actual", "due")}
    values |= {
        **{key: cell(top[key]) for key in ("department", "risk")},
        "step": cell(link(top["step"], already["process_page"])),
        "kind": kind["name"],
        "words": text(source["words"]),
        "source": cell(f"{link(LISTS['channels'][source['channel']], source['link'])}, {text(source['said_by'])}, {text(source['when'])}"),
        "example": f"{link(example['record'], example['link'])}: {text(example['shows'])}",
        "existing_card": cell(already["existing_card"]),
        **{key: sentence(already[key]) for key in ("searched", "process_says", "production_says")},
        "read_at": text(already["read_at"]),
        "example_read_at": text(example["read_at"]),
        "cause": sentence(analysis["cause"]),
        "native_has": text(analysis["native_has"]).rstrip("."),
        "native_missing": text(analysis["native_missing"]).rstrip("."),
        "touches": touches_text(analysis),
        "extras": "\n".join(f"- {key.replace('_', ' ').capitalize()}: {text(analysis['extra'][key])}" for key in kind["extra"]),
        "start_when": start_text(file),
        "done_when": done_text(file),
        "questions": questions_text(file),
        "not_covered": bullets(top.get("not_covered")) or "Nothing was left out.",
    }
    unknown = set(FIELD.findall(template)) - set(values)
    if unknown:
        raise ValueError("the template asks for unknown fields: " + ", ".join(sorted(unknown)))
    return FIELD.sub(lambda match: values[match[1]], template)


def fingerprint(file: dict) -> str:
    """Changes with every fact on the card except the hours written later, so an old verdict never covers a new text."""
    facts = {key: value for key, value in file.items() if key not in ("ready", "done")}
    facts["card"] = {key: value for key, value in section(file, "card").items() if key not in ("actual", "due")}
    return hashlib.sha256(json.dumps(facts, sort_keys=True, ensure_ascii=False).encode(errors="replace")).hexdigest()[:16]


def passed(file: dict) -> bool:
    ready = section(file, "ready")
    return ready.get("verdict") == "pass" and ready.get("card") == fingerprint(file)


def same(one: object, other: object) -> bool:
    return text(one).casefold() == text(other).casefold()


def record_ready(file: dict, by: str, verdict: str, note: str) -> list[str]:
    refused = gaps(file)
    if not text(by) or same(by, file.get("author")):
        refused.append("ready: the reader is somebody other than the author")
    if not text(note):
        refused.append("ready: say what was opened, or what stopped you")
    before = section(file, "ready")
    if verdict == "pass" and before.get("verdict") == "fail" and before.get("card") == fingerprint(file):
        refused.append(f"ready: {text(before.get('by'))} failed this same text; correct it first: {text(before.get('note'))}")
    if not refused:
        file["ready"] = {"by": text(by), "verdict": verdict, "note": text(note), "at": now(), "card": fingerprint(file)}
    return refused


def record_done(file: dict, by: str, built_by: str, proofs: dict[str, str], first_use: str) -> list[str]:
    refused = [] if passed(file) else ["done: this text of the card never passed „can start”"]
    if not text(by) or same(by, file.get("author")):
        refused.append("done: the checker is somebody other than the author")
    if not text(built_by) or same(by, built_by):
        refused.append("done: the checker is somebody other than the builder")
    wanted = [str(number) for number in range(1, len(rows(section(file, "card").get("done_when"))) + 1)]
    refused += [f"done: point {number} has no link to its proof" for number in wanted if not LINK.match(proofs.get(number, ""))]
    if not LINK.match(first_use or ""):
        refused.append("done: a link to the first real use")
    if not refused:
        file["done"] = {"by": text(by), "built_by": text(built_by), "at": now(), "card": fingerprint(file), "proofs": {number: proofs[number] for number in wanted}, "first_use": first_use}
    return refused


def now() -> str:
    return datetime.datetime.now().astimezone().isoformat(sep=" ", timespec="minutes")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("new").add_argument("kind", choices=sorted(LISTS["kinds"]))
    for name in ("check", "card", "ready", "done"):
        commands.add_parser(name).add_argument("file", type=Path)
    commands.choices["card"].add_argument("--template", type=Path, default=REFERENCES / "card-template.md")
    for name in ("ready", "done"):
        commands.choices[name].add_argument("--by", required=True)
    commands.choices["ready"].add_argument("--verdict", required=True, choices=("pass", "fail"))
    commands.choices["ready"].add_argument("--note", required=True)
    commands.choices["done"].add_argument("--built-by", required=True)
    commands.choices["done"].add_argument("--proof", action="append", default=[], metavar="N=LINK")
    commands.choices["done"].add_argument("--first-use", required=True)
    args = parser.parse_args(arguments)
    for stream in (sys.stdout, sys.stderr):  # an old Windows console cannot print every letter
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    if args.command == "new":
        print(json.dumps(blank(args.kind), ensure_ascii=False, indent=2))
        return 0
    try:
        file = json.loads(args.file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"cannot read {args.file}: {error}", file=sys.stderr)
        return 2
    if not isinstance(file, dict):
        print(f"{args.file} is not a request file", file=sys.stderr)
        return 2

    if args.command == "ready":
        refused = record_ready(file, args.by, args.verdict, args.note)
    elif args.command == "done":
        refused = record_done(file, args.by, args.built_by, dict(item.split("=", 1) for item in args.proof if "=" in item), args.first_use)
    else:
        refused = gaps(file)
    if refused:
        print("NO CARD. Missing:\n" + "\n".join(f"- {gap}" for gap in refused), file=sys.stderr)
        return 1
    if args.command in ("ready", "done"):
        args.file.write_text(json.dumps(file, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", errors="replace")
        print(f"{args.command} recorded in {args.file}")
    elif args.command == "check":
        print("complete: the card can be printed and read by somebody else")
    else:
        try:
            print(card(file, args.template.read_text(encoding="utf-8")))
        except (OSError, ValueError) as error:
            print(f"cannot use the template: {error}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
