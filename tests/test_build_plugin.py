from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "claude-plugin" / "build_plugin.py"
SPEC = importlib.util.spec_from_file_location("build_plugin", SCRIPT)
assert SPEC and SPEC.loader
build_plugin = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build_plugin)

# A tools repository of the shape the build reads: a module that lists the hook files and wires them for a hooks folder.
LISTER = '''import pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK_SOURCES = {"rm_guard.py": ROOT / "hooks" / "rm_guard.py", "words.py": ROOT / "scripts" / "words.py"}
EXTRA = ""


def lane_settings(hooks):
    entry = {"type": "command", "command": "python3", "args": [str(hooks / ("rm_guard.py" + EXTRA))], "timeout": 60, "onFailure": "block"}
    return {"permissions": {"deny": []}, "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [entry]}]}}
'''
GUARD = '''import json, sys
import words
call = json.load(sys.stdin)
if words.REFUSED in call["tool_input"].get("command", ""):
    print("refused: " + words.REFUSED, file=sys.stderr)
    sys.exit(2)
'''
DENIED = {"tool_name": "Bash", "tool_input": {"command": "rm -rf /tmp/x"}}
ALLOWED = {"tool_name": "Bash", "tool_input": {"command": "ls"}}


def clean_env() -> dict[str, str]:
    """Without GIT_DIR and its kin: inside a Git hook they would point every git call at the real repository."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          check=True, capture_output=True, text=True, env=clean_env())
    return done.stdout.strip()


class BuildPluginTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tools, self.skills, self.out = (Path(folder.name) / name for name in ("tools", "skills-repo", "built"))
        self.write(self.tools / "scripts/lister.py", LISTER)
        self.write(self.tools / "scripts/words.py", 'REFUSED = "rm -rf"\n')
        self.write(self.tools / "hooks/rm_guard.py", GUARD)
        self.write(self.tools / "agents/helper.md", "---\nname: helper\ndescription: Finds files.\nmodel: haiku\n---\nFind it.\n")
        self.write(self.tools / "own-skills/walk/SKILL.md", "---\nname: walk\ndescription: Use when walking.\n---\nWalk.\n")
        self.write(self.skills / "skills/review/SKILL.md", "---\nname: review\ndescription: Use when reviewing.\n---\nReview.\n")
        self.write(self.skills / "skills/review/scripts/tool.py", "print('tool')\n")
        self.write(self.skills / "skills/draft/notes.md", "no SKILL.md here\n")
        for repo in (self.tools, self.skills):
            git(repo, "init", "-q", "-b", "main")
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", "first")

    def write(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def build(self, *more: str, env: dict | None = None, **named: str) -> subprocess.CompletedProcess:
        options = {"--tools": str(self.tools), "--commit": "main", "--lister": "scripts/lister.py", "--agents": "agents",
                   "--skills": str(self.skills / "skills"), "--tools-skills": "own-skills", "--name": "demo", "--out": str(self.out)}
        options.update({"--" + key.replace("_", "-"): value for key, value in named.items()})
        return subprocess.run([sys.executable, str(SCRIPT), *(part for pair in options.items() for part in pair), *more],
                              capture_output=True, text=True, check=False, env=env or clean_env())

    def leftovers(self) -> list[str]:
        return sorted(p.name for p in self.out.parent.iterdir() if p.name.startswith("built") and p.name != "built")

    def built(self) -> Path:
        done = self.build()
        self.assertEqual(done.returncode, 0, done.stderr)
        return self.out / "demo"

    def hook(self, plugin: Path, call: dict) -> int:
        wired = json.loads((plugin / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]["hooks"][0]
        args = [arg.replace("${CLAUDE_PLUGIN_ROOT}", str(plugin)) for arg in wired["args"]]
        return subprocess.run([wired["command"], *args], input=json.dumps(call), text=True, capture_output=True, check=False).returncode

    def test_the_folder_is_a_plugin_listed_by_its_marketplace(self) -> None:
        plugin = self.built()
        manifest = json.loads((plugin / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "demo")
        self.assertIn(git(self.tools, "rev-parse", "main")[:7], manifest["version"])
        market = json.loads((self.out / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        self.assertTrue(market["name"] and market["owner"]["name"])
        self.assertEqual([(entry["name"], entry["source"]) for entry in market["plugins"]], [("demo", "./demo")])

    def test_hooks_agents_and_skills_are_the_committed_files(self) -> None:
        plugin = self.built()
        for built, source in (("hooks/rm_guard.py", self.tools / "hooks/rm_guard.py"), ("hooks/words.py", self.tools / "scripts/words.py"),
                              ("agents/helper.md", self.tools / "agents/helper.md"),
                              ("skills/walk/SKILL.md", self.tools / "own-skills/walk/SKILL.md"),
                              ("skills/review/SKILL.md", self.skills / "skills/review/SKILL.md"),
                              ("skills/review/scripts/tool.py", self.skills / "skills/review/scripts/tool.py")):
            self.assertEqual((plugin / built).read_bytes(), source.read_bytes(), built)
        self.assertFalse((plugin / "skills/draft").exists(), "a folder without SKILL.md is not a skill")

    def test_the_wiring_comes_from_the_tools_and_points_into_the_plugin(self) -> None:
        plugin = self.built()
        wired = json.loads((plugin / "hooks/hooks.json").read_text(encoding="utf-8"))
        self.assertEqual(list(wired["hooks"]), ["PreToolUse"])
        entry = wired["hooks"]["PreToolUse"][0]
        self.assertEqual(entry["matcher"], "Bash")
        self.assertEqual(entry["hooks"][0]["args"], ["${CLAUDE_PLUGIN_ROOT}/hooks/rm_guard.py"])
        self.assertEqual(entry["hooks"][0]["onFailure"], "block")

    def test_the_plugin_hook_refuses_what_the_source_hook_refuses(self) -> None:
        plugin = self.built()
        self.assertEqual(self.hook(plugin, DENIED), 2)
        self.assertEqual(self.hook(plugin, ALLOWED), 0)

    def test_an_uncommitted_edit_is_not_built(self) -> None:
        self.write(self.tools / "scripts/words.py", 'REFUSED = "never"\n')
        plugin = self.built()
        self.assertEqual((plugin / "hooks/words.py").read_text(encoding="utf-8"), 'REFUSED = "rm -rf"\n')

    def test_wiring_to_a_file_outside_the_list_fails_and_keeps_the_old_folder(self) -> None:
        plugin = self.built()
        before = (self.out / "build.json").read_text(encoding="utf-8")
        self.write(self.tools / "scripts/lister.py", LISTER.replace('EXTRA = ""', 'EXTRA = ".missing"'))
        git(self.tools, "commit", "-q", "-am", "wires a file nobody lists")
        done = self.build()
        self.assertEqual(done.returncode, 1)
        self.assertIn("rm_guard.py.missing", done.stderr)
        self.assertEqual((self.out / "build.json").read_text(encoding="utf-8"), before)
        self.assertTrue((plugin / "hooks/rm_guard.py").is_file())

    def test_check_passes_on_a_fresh_build_and_names_a_file_edited_by_hand(self) -> None:
        plugin = self.built()
        self.assertEqual(self.build("--check").returncode, 0)
        self.write(plugin / "hooks/words.py", 'REFUSED = "nothing"\n')
        self.write(plugin / "hooks/words.py.bak", "an old copy\n")
        done = self.build("--check")
        self.assertEqual(done.returncode, 1)
        self.assertIn("demo/hooks/words.py", done.stdout)
        self.assertIn("demo/hooks/words.py.bak", done.stdout)

    def test_check_names_a_newer_commit_of_the_tools(self) -> None:
        self.built()
        self.write(self.tools / "hooks/rm_guard.py", GUARD + "# changed\n")
        git(self.tools, "commit", "-q", "-am", "the guard changed")
        done = self.build("--check")
        self.assertEqual(done.returncode, 1)
        self.assertIn("demo/hooks/rm_guard.py", done.stdout)

    def test_python_bytecode_in_the_built_folder_is_not_drift(self) -> None:
        plugin = self.built()
        self.hook(plugin, ALLOWED)
        self.write(plugin / "hooks/__pycache__/words.cpython-312.pyc", "bytecode")
        self.assertEqual(self.build("--check").returncode, 0)

    def test_check_leaves_a_build_in_progress_alone(self) -> None:
        self.built()
        half = self.out.with_name("built.next")
        self.write(half / "half-built.txt", "another run is writing here\n")
        self.assertEqual(self.build("--check").returncode, 0)
        self.assertTrue((half / "half-built.txt").is_file())

    def everything(self) -> dict[str, bytes | None]:
        """Every path in the output folder with its bytes; None for a folder."""
        return {str(p.relative_to(self.out)): p.read_bytes() if p.is_file() else None for p in self.out.rglob("*")}

    def refused_and_untouched(self) -> str:
        before = self.everything()
        done = self.build()
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertEqual(self.everything(), before)
        self.assertIn(str(self.out), done.stderr)
        self.assertEqual(self.leftovers(), [])
        return done.stderr

    def test_a_folder_that_is_not_an_earlier_build_is_refused_and_stays_as_it_was(self) -> None:
        self.write(self.out / "notes/unsaved.md", "work nobody committed\n")
        self.refused_and_untouched()
        self.write(self.out / "build.json", "[]\n")  # another program's file of the same name
        self.refused_and_untouched()

    def test_a_build_with_a_foreign_file_in_it_is_refused_with_the_name_of_the_file(self) -> None:
        plugin = self.built()
        for foreign in (plugin / "hooks/my_notes.md", plugin / "hooks/__pycache__/my_notes.md"):
            self.write(foreign, "mine\n")
            self.assertIn("my_notes.md", self.refused_and_untouched())
            foreign.unlink()
        (plugin / "link").symlink_to("nowhere")
        self.assertIn("demo/link", self.refused_and_untouched())

    def test_a_build_of_another_plugin_is_refused(self) -> None:
        self.assertEqual(self.build(name="other").returncode, 0)
        self.refused_and_untouched()

    def test_an_earlier_build_and_an_empty_folder_are_replaced(self) -> None:
        self.out.mkdir()
        plugin = self.built()
        for bytecode in ("words.cpython-312.pyc", "words.cpython-312.pyc.140213"):  # the second: a hook killed while Python wrote it
            self.write(plugin / "hooks/__pycache__" / bytecode, "bytecode")
        self.write(self.tools / "scripts/words.py", 'REFUSED = "rm -r"\n')
        git(self.tools, "commit", "-q", "-am", "the word changed")
        self.built()
        self.assertEqual((plugin / "hooks/words.py").read_text(encoding="utf-8"), 'REFUSED = "rm -r"\n')
        self.assertEqual(self.leftovers(), [])

    def test_the_earlier_build_is_back_in_place_when_the_new_one_cannot_be_moved(self) -> None:
        self.built()
        before = self.everything()
        with self.assertRaises(OSError):
            build_plugin.replace(self.out.with_name("built.next-gone"), self.out)  # nothing there: the second rename fails
        self.assertTrue(self.out.is_dir(), "the earlier build is gone from its place")
        self.assertEqual(self.everything(), before)
        self.assertEqual(self.leftovers(), [])

    def test_git_variables_of_a_hook_do_not_send_the_build_to_another_repository(self) -> None:
        done = self.build(env={**clean_env(), "GIT_DIR": str(self.skills / ".git"), "GIT_WORK_TREE": str(self.skills)})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue((self.out / "demo/hooks/rm_guard.py").is_file())

    def test_a_named_folder_that_the_commit_lacks_fails_the_build(self) -> None:
        for option in ("agents", "tools_skills"):
            done = self.build(**{option: "moved-away"})
            self.assertEqual(done.returncode, 1, option)
            self.assertIn("moved-away", done.stderr)
        self.assertEqual(self.leftovers(), [])

    def test_a_listed_file_that_was_never_committed_fails_with_its_name_and_no_leftover(self) -> None:
        self.write(self.tools / "scripts/lister.py", LISTER.replace('"words.py": ROOT / "scripts" / "words.py"',
                                                                    '"words.py": ROOT / "scripts" / "words.py", "gone.py": ROOT / "gone.py"'))
        git(self.tools, "commit", "-q", "-am", "lists a file nobody committed")
        done = self.build()
        self.assertEqual(done.returncode, 1)
        self.assertIn("not built", done.stderr)
        self.assertIn("gone.py", done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        self.assertEqual(self.leftovers(), [])

    def test_fetch_builds_what_the_server_has_now(self) -> None:
        clone = self.tools.with_name("clone")
        subprocess.run(["git", "clone", "-q", str(self.tools), str(clone)], check=True, env=clean_env())
        self.write(self.tools / "scripts/words.py", 'REFUSED = "rm -r"\n')
        git(self.tools, "commit", "-q", "-am", "the word changed")
        self.assertEqual(self.build(tools=str(clone), commit="origin/main").returncode, 0)
        self.assertEqual((self.out / "demo/hooks/words.py").read_text(encoding="utf-8"), 'REFUSED = "rm -rf"\n')
        self.assertEqual(self.build("--fetch", "--check", tools=str(clone), commit="origin/main").returncode, 1)
        self.assertEqual(self.build("--fetch", tools=str(clone), commit="origin/main").returncode, 0)
        self.assertEqual((self.out / "demo/hooks/words.py").read_text(encoding="utf-8"), 'REFUSED = "rm -r"\n')


if __name__ == "__main__":
    unittest.main()
