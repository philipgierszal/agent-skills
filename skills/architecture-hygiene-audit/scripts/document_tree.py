#!/usr/bin/env python3
"""Check that a repository's documents and research form one tree. Read-only.

    python document_tree.py --repo <repo> [--root README.md] [--research docs/research]

Findings (JSON on stdout, exit 1 when there are any):

- ``orphan-document``: a document that no chain of links from the root index reaches;
- ``unclear-name``: a document or folder whose name is only a ticket id, a date or a word such as ``notes``;
- ``incomplete-study``: a study (a folder with a README below ``--research``) without a question, reasons, a decision or sources;
- ``unlisted-study``: a study that the research index does not link to.

A finding is a candidate: names, headings and links are read as text, so a person confirms it.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

DOCUMENTS = (".md", ".mdx", ".rst", ".txt", ".html", ".pdf", ".docx")
LINK = re.compile(r"\]\(\s*<?([^)>\s]+)|(?:href|src)=[\"']([^\"']+)|^\[[^\]]+\]:\s*(\S+)", re.M)
VAGUE = re.compile(r"(?:[a-z]{1,5}-?\d+|[\d._-]+|notes?|misc|new|temp|tmp|untitled|draft|final|stuff)", re.I)
PARTS = {
    "question": re.compile(r"^#+ .*(?:\?|question)", re.I | re.M),
    "reasons": re.compile(r"^#+ .*(?:why|reason|rationale)", re.I | re.M),
    "decision": re.compile(r"^#+ .*(?:decision|decided|outcome)", re.I | re.M),
}
SOURCES = re.compile(r"^#+ .*(?:sources|references|evidence)", re.I | re.M)


def repository_files(repo: Path) -> list[str]:
    """Tracked and non-ignored untracked paths that exist in the worktree."""
    output = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        check=True,
        capture_output=True,
    ).stdout
    names = {item.decode("utf-8", errors="surrogateescape") for item in output.split(b"\0") if item}
    return sorted(name for name in names if (repo / name).is_file())


def _text(repo: Path, path: str) -> str:
    if path.endswith((".pdf", ".docx")):
        return ""
    return (repo / path).read_text(encoding="utf-8", errors="replace")


def links(repo: Path, path: str, files: set[str]) -> set[str]:
    """Files that a document links to; a link to a folder means its README."""
    found = set()
    for groups in LINK.findall(_text(repo, path)):
        target = unquote(next(filter(None, groups)).split("#")[0].split("?")[0])
        if not target or re.match(r"[a-z][a-z0-9+.-]*:", target, re.I):
            continue
        base = "" if target.startswith("/") else posixpath.dirname(path)
        full = posixpath.normpath(posixpath.join(base, target.lstrip("/")))
        found |= {name for name in (full, posixpath.normpath(posixpath.join(full, "README.md"))) if name in files}
    return found


def _reachable(repo: Path, root: str, files: set[str]) -> set[str]:
    seen, queue = {root}, [root]
    while queue:
        new = links(repo, queue.pop(), files) - seen
        seen |= new
        queue += [name for name in new if name.endswith(DOCUMENTS)]
    return seen


def audit(repo: Path, root: str = "README.md", research: str | None = None) -> list[dict[str, str]]:
    files = set(repository_files(repo))
    if root not in files:
        return [{"class": "orphan-document", "path": root, "why": "the root index does not exist"}]
    documents = [name for name in sorted(files) if name.endswith(DOCUMENTS) and not Path(name).name.startswith("requirements")]
    seen = _reachable(repo, root, files)
    out = [{"class": "orphan-document", "path": name, "why": f"not reachable from {root}"} for name in documents if name not in seen]
    places = {name for path in documents for name in [path, *map(str, Path(path).parents)] if name != "."}
    out += [
        {"class": "unclear-name", "path": name, "why": "the name does not say what is inside"}
        for name in sorted(places)
        if VAGUE.fullmatch(Path(name).stem if name in files else Path(name).name)
    ]
    if research:
        out += _studies(repo, research.strip("/"), files)
    return out


def _studies(repo: Path, research: str, files: set[str]) -> list[dict[str, str]]:
    index = research + "/README.md"
    listed = links(repo, index, files) if index in files else set()
    out = [] if index in files else [{"class": "unlisted-study", "path": index, "why": "the research index does not exist"}]
    for readme in sorted(name for name in files if name.startswith(research + "/") and name.endswith("/README.md") and name != index):
        folder, text = posixpath.dirname(readme), _text(repo, readme)
        missing = [part for part, pattern in PARTS.items() if not pattern.search(text)]
        if not SOURCES.search(text) and not any(posixpath.dirname(name) == folder and Path(name).stem.lower() in {"sources", "references"} for name in files):
            missing.append("sources")
        if missing == [*PARTS, "sources"] and readme not in listed:
            continue  # a folder of material inside a study, or an area page
        if missing:
            out.append({"class": "incomplete-study", "path": readme, "why": "missing: " + ", ".join(missing)})
        if readme not in listed:
            out.append({"class": "unlisted-study", "path": readme, "why": f"no link in {index}"})
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check that documents and research form one tree.")
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--root", default="README.md", help="the one root index")
    parser.add_argument("--research", help="folder that holds the studies, for example docs/research")
    args = parser.parse_args(argv)
    findings = audit(args.repo.resolve(), args.root, args.research)
    print(json.dumps(findings, indent=2))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
