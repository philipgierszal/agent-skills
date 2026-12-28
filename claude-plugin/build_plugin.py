#!/usr/bin/env python3
"""Build one Claude Code plugin from the hooks, subagent definitions and skills that are copied to each machine today.

Nothing is written by hand a second time. The hook files and their wiring come from a commit of the tools repository:
its lister module names the files (``HOOK_SOURCES``: {installed name: path}) and wires them for any hooks folder
(``lane_settings(hooks)["hooks"]``), here for ``${CLAUDE_PLUGIN_ROOT}/hooks``. Subagent definitions come from the same
commit, skills from this repository's commit and from the tools commit. Uncommitted edits are never built.

The result is a local marketplace: ``<out>/.claude-plugin/marketplace.json`` lists the one plugin ``<out>/<name>/``, and
``<out>/build.json`` records the two commits and a hash of every file. ``--check`` builds again beside the folder and
names every file that differs, so a hand edit or a newer commit shows as drift. A build replaces only an earlier build of
the same plugin: a folder with anything else in it is refused and left as it is.

    python claude-plugin/build_plugin.py --fetch    # build claude-plugin/built/ from what the server has now
    python claude-plugin/build_plugin.py --check    # exit 1 and the differing files when the folder is stale or edited
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOT_MARK = "${CLAUDE_PLUGIN_ROOT}/hooks"
BYTECODE = re.compile(r"\.pyc(\.\d+)?$")  # with a number: Python's own file before its rename
LISTING = """import json, pathlib, sys
tree, module = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
sys.path.insert(0, str((tree / module).parent))
tools = __import__(module.stem)
print(json.dumps({"files": {name: str(pathlib.Path(path).resolve().relative_to(tree)) for name, path in tools.HOOK_SOURCES.items()},
                  "hooks": tools.lane_settings(pathlib.Path(sys.argv[3]))["hooks"]}))"""


class BuildError(Exception):
    pass


def git(repo: Path, *args: str, text: bool = True):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}  # inside a Git hook they name another repository
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=text, check=False, env=env)
    if done.returncode:
        said = done.stderr if text else done.stderr.decode("utf-8", "replace")
        raise BuildError("git %s in %s: %s" % (" ".join(args), repo, said.strip()))
    return done.stdout.strip() if text else done.stdout


def export(repo: Path, commit: str, tree: Path) -> str:
    """The files of ``commit`` in ``tree``; returns the full commit id."""
    full = git(repo, "rev-parse", "--verify", commit + "^{commit}")
    with tarfile.open(fileobj=io.BytesIO(git(repo, "archive", full, text=False))) as archive:
        archive.extractall(tree, filter="data")
    return full


def listed(tree: Path, lister: str) -> dict:
    """{"files": {installed name: path in the tools tree}, "hooks": the wiring for the plugin's hooks folder}."""
    done = subprocess.run([sys.executable, "-B", "-c", LISTING, str(tree), lister, ROOT_MARK], capture_output=True, text=True,
                          cwd=tree, check=False)
    if done.returncode:
        raise BuildError("%s of the tools commit does not list its hooks: %s" % (lister, done.stderr.strip().splitlines()[-1:]))
    try:
        return json.loads(done.stdout)
    except ValueError:
        raise BuildError("%s of the tools commit prints more than its list: %r" % (lister, done.stdout[:200])) from None


def wired_files(hooks: dict) -> set[str]:
    """Names of the files in the plugin's hooks folder that the wiring starts."""
    found: set[str] = set()

    def walk(node) -> None:
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        elif isinstance(node, str) and ROOT_MARK + "/" in node:
            found.add(node.split(ROOT_MARK + "/", 1)[1].split('"')[0].split()[0])
    walk(hooks)
    return found


def folder(path: Path, named: str) -> Path:
    if not path.is_dir():
        raise BuildError("the commit has no folder %s" % named)
    return path


def copy_skills(source: Path, target: Path) -> None:
    for skill in sorted(p for p in source.iterdir() if (p / "SKILL.md").is_file()):
        if (target / skill.name).exists():
            raise BuildError("two skills are named %s" % skill.name)
        shutil.copytree(skill, target / skill.name)


def snapshot(folder: Path) -> dict[str, str]:
    """{path: sha256} of what lies in ``folder``, without Python's bytecode and the record itself."""
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc" and p.relative_to(folder) != Path("build.json")}


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def build(args: argparse.Namespace, out: Path) -> None:
    """The marketplace folder ``out`` with the one plugin in it."""
    plugin = out / args.name
    skills_repo = git(args.skills, "rev-parse", "--show-toplevel")
    if args.fetch:
        git(args.tools, "fetch", "-q", "origin")
    with tempfile.TemporaryDirectory(prefix="plugin-tools-") as one, tempfile.TemporaryDirectory(prefix="plugin-skills-") as two:
        tools, own = Path(one).resolve(), Path(two).resolve()
        tools_commit = export(args.tools, args.commit, tools)
        skills_commit = export(skills_repo, args.skills_commit, own)
        seen = git(args.tools, "log", "-1", "--format=%cI", tools_commit)
        main_has = listed(tools, args.lister)
        missing = sorted(wired_files(main_has["hooks"]) - set(main_has["files"]))
        if missing:
            raise BuildError("the wiring starts files that the list of hook files does not have: %s" % ", ".join(missing))
        (plugin / "hooks").mkdir(parents=True)
        for name, path in main_has["files"].items():
            if not (tools / path).is_file() or Path(name).name != name:
                raise BuildError("the list of hook files names %s (%s), which the commit does not have as one file" % (name, path))
            shutil.copy2(tools / path, plugin / "hooks" / name)
        write_json(plugin / "hooks" / "hooks.json", {"description": "The guards of a worker, wired by the tools repository itself.",
                                                     "hooks": main_has["hooks"]})
        if args.agents:
            shutil.copytree(folder(tools / args.agents, args.agents), plugin / "agents")
        (plugin / "skills").mkdir()
        inside = Path(git(args.skills, "rev-parse", "--show-prefix") or ".")
        copy_skills(folder(own / inside, str(inside)), plugin / "skills")
        if args.tools_skills:
            copy_skills(folder(tools / args.tools_skills, args.tools_skills), plugin / "skills")
    version = "1.0.0+tools.%s.skills.%s" % (tools_commit[:7], skills_commit[:7])
    about = "Worker guards (hooks), named subagents and skills as one unit, built from committed files."
    write_json(plugin / ".claude-plugin" / "plugin.json", {"name": args.name, "version": version, "description": about,
                                                           "author": {"name": args.owner}})
    write_json(out / ".claude-plugin" / "marketplace.json", {
        "name": args.name + "-local", "owner": {"name": args.owner}, "description": "The one plugin built on this machine.",
        "plugins": [{"name": args.name, "source": "./" + args.name, "description": about}]})
    write_json(out / "build.json", {"plugin": args.name, "version": version,
                                    "sources": {"tools": tools_commit, "tools_committed": seen, "skills": skills_commit},
                                    "files": snapshot(out)})


def refuse_foreign(out: Path, name: str) -> None:
    """Raises unless ``out`` is missing, empty or an earlier build of plugin ``name`` with nothing added to it."""
    if not out.exists() or (out.is_dir() and not any(out.iterdir())):
        return
    try:
        record = json.loads((out / "build.json").read_text(encoding="utf-8"))
        ours = set(record["files"]) | {"build.json"} if record["plugin"] == name else None
    except (OSError, ValueError, KeyError, TypeError):
        ours = None
    if ours is None:
        raise BuildError("%s is not an earlier build of %s; it was left as it is, choose another --out" % (out, name))
    foreign = sorted(path for p in out.rglob("*") if (p.is_symlink() or not p.is_dir()) and not BYTECODE.search(p.name)
                     and (path := str(p.relative_to(out))) not in ours)
    if foreign:
        raise BuildError("%s holds files that the build did not make; it was left as it is, move them out first: %s%s"
                         % (out, ", ".join(foreign[:5]), " and %d more" % (len(foreign) - 5) if len(foreign) > 5 else ""))


def replace(fresh: Path, out: Path) -> None:
    """``fresh`` takes the place of ``out``. A hook that starts between the two renames fails, and a failed guard refuses.
    When the second rename fails, the earlier build goes back to its place."""
    old = fresh.with_name(fresh.name + ".old")
    if out.exists():
        out.rename(old)
    try:
        fresh.rename(out)
    except OSError:
        if old.exists():
            old.rename(out)
        raise
    shutil.rmtree(old, ignore_errors=True)


def drift(fresh: Path, out: Path) -> list[str]:
    wanted, found = snapshot(fresh), snapshot(out) if out.is_dir() else {}
    return ["%s: %s" % ("missing" if path not in found else "not built from a commit" if path not in wanted else "differs", path)
            for path in sorted(set(wanted) | set(found)) if wanted.get(path) != found.get(path)]


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--tools", type=Path, default=Path.home() / "work" / "optiguard-procesy", help="checkout of the tools repository")
    p.add_argument("--commit", default="origin/main", help="its commit to build from (default: origin/main, as last fetched)")
    p.add_argument("--fetch", action="store_true", help="fetch the tools repository's origin first, so origin/main is the server's")
    p.add_argument("--lister", default="scripts/vm_headless.py", help="module in it with HOOK_SOURCES and lane_settings(hooks)")
    p.add_argument("--agents", default=".agents/backup/claude-agents", help="folder of subagent definitions in it ('' for none)")
    p.add_argument("--tools-skills", default=".agents/skills", help="folder of skills in it ('' for none)")
    p.add_argument("--skills", type=Path, default=REPO / "skills", help="folder of skills in a checkout (default: this repository's)")
    p.add_argument("--skills-commit", default="HEAD", help="commit of that checkout to build from (default: HEAD)")
    p.add_argument("--name", default="optiguard", help="plugin name; it prefixes every skill and subagent")
    p.add_argument("--owner", default="agent-skills build", help="owner name written in the marketplace file")
    p.add_argument("--out", type=Path, default=REPO / "claude-plugin" / "built", help="the marketplace folder to write")
    p.add_argument("--check", action="store_true", help="build beside the folder and report what differs; change nothing")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    out = args.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    # a folder of this run's own, beside the target: a check and a build at the same moment never share one
    fresh = Path(tempfile.mkdtemp(prefix=out.name + (".check-" if args.check else ".next-"), dir=out.parent))
    try:
        fresh.chmod(0o755)
        build(args, fresh)
        record = json.loads((fresh / "build.json").read_text(encoding="utf-8"))
        if args.check:
            differs = drift(fresh, out)
            print("\n".join(differs) if differs else "%s is the build of %s" % (out, record["version"]))
            return 1 if differs else 0
        refuse_foreign(out, args.name)
        replace(fresh, out)
        print("built %s %s (tools commit of %s): %d files in %s"
              % (args.name, record["version"], record["sources"]["tools_committed"], len(record["files"]), out))
        return 0
    except (BuildError, OSError, ValueError) as exc:
        print("not built: %s" % exc, file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(fresh, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
