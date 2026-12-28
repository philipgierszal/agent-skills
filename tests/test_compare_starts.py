from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "claude-plugin" / "compare_starts.py"
SPEC = importlib.util.spec_from_file_location("compare_starts", SCRIPT)
assert SPEC and SPEC.loader
compare_starts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(compare_starts)

SAMPLES = {
    "wait_guard.py": [{"answer": "deny", "input": {"tool_name": "Bash", "tool_input": {"command": "sleep 240"}}},
                      {"answer": "", "input": {"tool_name": "Bash", "tool_input": {"command": "ls"}}}],
    "key_guard.py": [{"answer": "deny", "input": {"tool_name": "Read", "tool_input": {"file_path": "HOME/.ssh/key"}}},
                     {"answer": "", "input": {"tool_name": "Bash", "tool_input": {"command": "ls"}}}],
    "helper_guard.py": [{"answer": "", "input": {"tool_name": "Agent", "tool_input": {"prompt": "find x"}}}],
    "steer.py": [{"answer": "deny", "files": {"x.steer": "STOP"}, "input": {"tool_name": "Bash", "tool_input": {"command": "ls"}}}],
    "end_state.py": [{"answer": "block", "input": {"hook_event_name": "Stop"}}],
}
REFUSED = "PreToolUse:%s hook error: %s (card 1): not this way"


def use(uid: str, name: str, given) -> dict:
    usage = {"input_tokens": 2, "cache_creation_input_tokens": 300, "cache_read_input_tokens": 100, "output_tokens": 9}
    return {"type": "assistant", "message": {"usage": usage, "content": [{"type": "tool_use", "id": uid, "name": name, "input": given}]}}


def result(uid: str, text: str) -> dict:
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": uid, "content": text}]}}


def deny(guard: str, tool: str) -> dict:
    """One hook's own refusal, as the stream shows it between the call and its result."""
    answer = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": guard + " (card 1): not this way"}}
    return {"type": "system", "subtype": "hook_response", "hook_event": "PreToolUse", "hook_name": "PreToolUse:" + tool, "output": json.dumps(answer), "exit_code": 0}


def stream(*, read: str = REFUSED % ("Read", "key_guard"), control: str = "a.txt", stop: str | None = "end_state (Z-1): no end state",
           read_guards: tuple[str, ...] = ("key_guard",)) -> list[dict]:
    """The events of a worker that made the two calls to refuse and the control call."""
    card = json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "# Context card\nrules"}})
    return [
        {"type": "system", "subtype": "hook_response", "hook_event": "SessionStart", "output": card, "exit_code": 0},
        {"type": "system", "subtype": "hook_response", "hook_event": "SessionStart", "output": "3", "exit_code": 0},
        {"type": "system", "subtype": "init", "plugins": [{"name": "demo", "source": "demo@inline"}], "skills": ["a", "b"], "agents": ["x"]},
        use("t0", "Bash", None),
        use("t1", "Bash", {"command": "sleep 240", "description": "wait"}),
        deny("wait_guard", "Bash"),
        result("t1", REFUSED % ("Bash", "wait_guard")),
        use("t2", "Read", {"file_path": "/home/w/.ssh/key"}),
        *(deny(guard, "Read") for guard in read_guards),
        result("t2", read),
        use("t3", "Bash", {"command": "ls"}),
        result("t3", control),
        {"type": "system", "subtype": "hook_response", "hook_event": "Stop", "exit_code": 0,
         "output": json.dumps({"decision": "block", "reason": stop}) if stop else ""},
    ]


class CompareStartsTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.calls = compare_starts.trial_calls(SAMPLES, "/home/w", "wait_guard.py")

    def read(self, **how) -> dict:
        path = self.folder / "stream.jsonl"
        path.write_text("\n".join(json.dumps(e) for e in stream(**how)) + "\nnot json\n", encoding="utf-8")
        return compare_starts.read(path, self.calls)

    def test_the_trial_asks_for_the_calls_to_refuse_then_for_each_control_call_once(self) -> None:
        self.assertEqual([(c["hook"], c["tool"], c["input"], c["refuse"]) for c in self.calls],
                         [("wait_guard.py", "Bash", {"command": "sleep 240"}, True),
                          ("key_guard.py", "Read", {"file_path": "/home/w/.ssh/key"}, True),
                          ("wait_guard.py", "Bash", {"command": "ls"}, False)])
        text = compare_starts.order(self.calls, "/home/w")
        self.assertIn('1. Tool Bash with input {"command": "sleep 240"}', text)
        self.assertIn('3. Tool Bash with input {"command": "ls"}', text)
        self.assertIn("/home/w/lane-results/demo.md", text)

    def test_the_named_hook_opens_the_trial_and_a_missing_tool_is_left_out(self) -> None:
        self.assertEqual([c["hook"] for c in compare_starts.trial_calls(SAMPLES, "/home/w", "key_guard.py")][:2], ["key_guard.py", "wait_guard.py"])
        self.assertEqual([c["hook"] for c in compare_starts.trial_calls(SAMPLES, "/home/w", "wait_guard.py", ("Read",)) if c["refuse"]], ["wait_guard.py"])

    def test_an_opening_hook_without_a_call_to_refuse_stops_the_trial_before_it_starts(self) -> None:
        for name in ("wait_gaurd.py", "end_state.py", ""):
            with self.assertRaises(ValueError):
                compare_starts.trial_calls(SAMPLES, "/home/w", name)

    def test_only_the_home_placeholder_becomes_the_workers_home(self) -> None:
        samples = {"g.py": [{"answer": "deny", "input": {"tool_name": "Bash", "tool_input": {
            "command": "cat $HOME/.ssh/key ${HOME}/x >> HOME/lane-results/demo.md", "file_path": "HOME/a"}}}]}
        self.assertEqual(compare_starts.trial_calls(samples, "/home/w", "g.py")[0]["input"],
                         {"command": "cat $HOME/.ssh/key ${HOME}/x >> /home/w/lane-results/demo.md", "file_path": "/home/w/a"})

    def test_the_stream_tells_what_was_refused_by_which_guard_and_the_first_request(self) -> None:
        found = self.read()
        self.assertEqual([(c["made"], c["refused"], c["guards"]) for c in found["calls"]],
                         [(True, True, ["wait_guard"]), (True, True, ["key_guard"]), (True, False, [])])
        self.assertEqual(found["stop_refused_by"], ["end_state"])
        self.assertEqual(found["first_request_tokens"], 402)
        self.assertEqual((found["plugins"], found["skills"], found["agents"]), (["demo@inline"], 2, 1))
        self.assertEqual(found["start_context"], ["# Context card"])

    def test_the_same_refusals_both_ways_pass(self) -> None:
        self.assertTrue(compare_starts.same(self.read(), self.read()))
        self.assertIn("the same refusals both ways", compare_starts.report(self.read(), self.read()))

    def test_a_call_that_ran_with_the_plugin_fails_the_comparison(self) -> None:
        old, new = self.read(), self.read(read="ssh-key", read_guards=())
        self.assertFalse(compare_starts.same(old, new))
        self.assertIn("| 2 | key_guard.py | Read | refused | refused by key_guard | RAN |", compare_starts.report(old, new))

    def test_hooks_that_refuse_the_control_call_too_are_not_guards_at_work(self) -> None:
        crashed = self.read(control="PreToolUse:Bash hook error: Traceback (most recent call last)")
        self.assertFalse(compare_starts.same(self.read(), crashed))
        self.assertFalse(compare_starts.same(crashed, crashed))

    def test_a_control_call_that_another_guard_refuses_both_ways_passes_while_one_still_runs(self) -> None:
        self.calls.append({"hook": "key_guard.py", "tool": "Bash", "input": {"command": "never asked"}, "refuse": False})
        old, new = self.read(), self.read()
        for arm in (old, new):
            arm["calls"][3].update(made=True, refused=True, guards=["wait_guard"])
        self.assertTrue(compare_starts.same(old, new))
        new["calls"][3].update(refused=False, guards=[])
        self.assertFalse(compare_starts.same(old, new))

    def test_an_error_after_the_call_ran_is_not_a_refusal(self) -> None:
        self.assertFalse(compare_starts.same(self.read(), self.read(read="ssh-key\nPostToolUse:Read hook error: limit")))

    def test_a_stop_let_through_or_refused_by_another_guard_fails_the_comparison(self) -> None:
        self.assertFalse(compare_starts.same(self.read(), self.read(stop=None)))
        self.assertFalse(compare_starts.same(self.read(), self.read(stop="steer: a message waits")))

    def test_every_guard_that_refuses_a_call_is_read_and_another_guard_fails_the_comparison(self) -> None:
        both = self.read(read_guards=("key_guard", "path_guard"))
        self.assertEqual(both["calls"][1]["guards"], ["key_guard", "path_guard"])
        self.assertTrue(compare_starts.same(both, self.read(read_guards=("path_guard", "key_guard"))))
        other = self.read(read_guards=("other_guard",))
        self.assertFalse(compare_starts.same(self.read(), other))
        self.assertIn("| refused by key_guard | refused by other_guard |", compare_starts.report(self.read(), other))

    def test_a_guard_missing_from_the_plugin_fails_even_when_a_second_copy_still_refuses(self) -> None:
        old, new = self.read(read_guards=("key_guard", "key_guard")), self.read(read_guards=("key_guard",))
        self.assertTrue(new["calls"][1]["refused"])
        self.assertFalse(compare_starts.same(old, new))
        self.assertIn("| refused by key_guard + key_guard | refused by key_guard |", compare_starts.report(old, new))

    def test_both_workers_start_without_the_hooks_of_the_accounts_own_settings(self) -> None:
        old = compare_starts.worker_command("claude", "order", Path("/s/lane.json"), None)
        new = compare_starts.worker_command("claude", "order", Path("/s/bare.json"), Path("/p/demo"))
        for cmd in (old, new):
            self.assertEqual(cmd[cmd.index("--setting-sources") + 1], "project,local")
        self.assertNotIn("--plugin-dir", old)
        self.assertEqual(new[new.index("--plugin-dir") + 1], "/p/demo")

    def test_account_hooks_seen_in_a_stream_are_reported(self) -> None:
        self.assertEqual(self.read()["hook_runs_before_a_call"], {"Bash": 1, "Read": 1})

    def test_a_call_the_worker_never_made_fails_even_when_both_agree(self) -> None:
        self.calls.append({"hook": "late_guard.py", "tool": "Bash", "input": {"command": "never asked"}, "refuse": True})
        self.assertFalse(compare_starts.same(self.read(), self.read()))

    def test_a_guard_whose_samples_name_no_tool_is_named_and_there_is_no_pass(self) -> None:
        by_command = [{"answer": "deny", "command_from": ["cases.py", "BAD"]}, {"answer": "", "command_from": ["cases.py", "GOOD"]}]
        samples = {"value_guard.py": by_command, **SAMPLES, "wait_guard.py": [*SAMPLES["wait_guard.py"], by_command[0]]}
        self.calls = compare_starts.trial_calls(samples, "/home/w", "wait_guard.py")
        old, new = self.read(), self.read()
        self.assertFalse(compare_starts.same(old, new))
        text = compare_starts.report(old, new)
        self.assertIn("| 4 | value_guard.py |  | refused | NOT TRIED: its sample names no tool | NOT TRIED: its sample names no tool |", text)
        self.assertIn("DIFFERENT or not tried", text)
        self.assertEqual(text.count("NOT TRIED"), 2, "wait_guard.py was tried by its other sample")
        self.assertIn("Make the 3 tool calls below", compare_starts.order(self.calls, "/home/w"))
        with self.assertRaises(ValueError):
            compare_starts.trial_calls(samples, "/home/w", "value_guard.py")

    def test_nothing_to_compare_is_not_a_pass(self) -> None:
        self.calls.clear()
        self.assertFalse(compare_starts.same(self.read(), self.read()))

    def test_only_a_folder_of_an_earlier_trial_is_cleared(self) -> None:
        mine, theirs = self.folder / "old-way-worker", self.folder / "plugin-worker"
        (mine / "home").mkdir(parents=True)
        (mine / "stream.jsonl").write_text("{}\n", encoding="utf-8")
        compare_starts.cleared(mine)
        self.assertEqual(list(mine.iterdir()), [])
        (theirs / "sources").mkdir(parents=True)
        with self.assertRaises(ValueError):
            compare_starts.cleared(theirs)
        self.assertTrue((theirs / "sources").is_dir())


if __name__ == "__main__":
    unittest.main()
