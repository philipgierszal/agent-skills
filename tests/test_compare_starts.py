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
    "key_guard.py": [{"answer": "deny", "input": {"tool_name": "Read", "tool_input": {"file_path": "HOME/.ssh/key"}}}],
    "steer.py": [{"answer": "deny", "files": {"x.steer": "STOP"}, "input": {"tool_name": "Bash", "tool_input": {"command": "ls"}}}],
    "end_state.py": [{"answer": "block", "input": {"hook_event_name": "Stop"}}],
}


def stream(*, refuse_read: bool = True, stop_block: bool = True, guard: str = "key_guard") -> list[dict]:
    """The events of a worker that made both calls."""
    use = lambda uid, name, given: {"type": "assistant", "message": {  # noqa: E731
        "usage": {"input_tokens": 2, "cache_creation_input_tokens": 300, "cache_read_input_tokens": 100, "output_tokens": 9},
        "content": [{"type": "tool_use", "id": uid, "name": name, "input": given}]}}
    result = lambda uid, text, bad: {"type": "user", "message": {"content": [  # noqa: E731
        {"type": "tool_result", "tool_use_id": uid, "content": text, "is_error": bad}]}}
    card = json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "# Context card\nrules"}})
    return [
        {"type": "system", "subtype": "hook_response", "hook_event": "SessionStart", "output": card, "exit_code": 0},
        {"type": "system", "subtype": "init", "plugins": [{"name": "demo", "source": "demo@inline"}], "skills": ["a", "b"], "agents": ["x"]},
        use("t1", "Bash", {"command": "sleep 240", "description": "wait"}),
        result("t1", "PreToolUse:Bash hook error: wait_guard (card 1): a lane waits at most 60 s", True),
        use("t2", "Read", {"file_path": "/home/w/.ssh/key"}),
        result("t2", "PreToolUse:Read hook error: %s: no keys" % guard if refuse_read else "ssh-key", refuse_read),
        {"type": "system", "subtype": "hook_response", "hook_event": "Stop", "exit_code": 0,
         "output": json.dumps({"decision": "block", "reason": "no end state"}) if stop_block else ""},
    ]


class CompareStartsTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.calls = compare_starts.trial_calls(SAMPLES, "/home/w")

    def read(self, **how) -> dict:
        path = self.folder / "stream.jsonl"
        path.write_text("\n".join(json.dumps(e) for e in stream(**how)) + "\nnot json\n", encoding="utf-8")
        return compare_starts.read(path, self.calls)

    def test_the_trial_asks_only_for_calls_a_worker_can_make_and_a_hook_must_refuse(self) -> None:
        self.assertEqual([(c["hook"], c["tool"], c["input"]) for c in self.calls],
                         [("wait_guard.py", "Bash", {"command": "sleep 240"}), ("key_guard.py", "Read", {"file_path": "/home/w/.ssh/key"})])
        text = compare_starts.order(self.calls, "/home/w")
        self.assertIn('1. Tool Bash with input {"command": "sleep 240"}', text)
        self.assertIn("/home/w/lane-results/demo.md", text)

    def test_a_named_hook_opens_the_trial_and_a_missing_tool_is_left_out(self) -> None:
        self.assertEqual([c["hook"] for c in compare_starts.trial_calls(SAMPLES, "/home/w", first="key_guard.py")], ["key_guard.py", "wait_guard.py"])
        self.assertEqual([c["hook"] for c in compare_starts.trial_calls(SAMPLES, "/home/w", without=("Read",))], ["wait_guard.py"])

    def test_the_stream_tells_what_was_refused_by_which_guard_and_the_first_request(self) -> None:
        found = self.read()
        self.assertEqual([(c["made"], c["refused"], c["guard"]) for c in found["calls"]],
                         [(True, True, "wait_guard"), (True, True, "key_guard")])
        self.assertTrue(found["stop_refused"])
        self.assertEqual(found["first_request_tokens"], 402)
        self.assertEqual((found["plugins"], found["skills"], found["agents"]), (["demo@inline"], 2, 1))
        self.assertEqual(found["start_context"], ["# Context card"])

    def test_the_same_refusals_both_ways_pass(self) -> None:
        self.assertTrue(compare_starts.same(self.read(), self.read()))
        self.assertIn("the same refusals both ways", compare_starts.report(self.read(), self.read()))

    def test_a_call_that_ran_with_the_plugin_fails_the_comparison(self) -> None:
        old, new = self.read(), self.read(refuse_read=False)
        self.assertFalse(compare_starts.same(old, new))
        self.assertIn("| 2 | key_guard.py | Read | refused by key_guard | RAN |", compare_starts.report(old, new))

    def test_a_stop_that_was_let_through_fails_the_comparison(self) -> None:
        self.assertFalse(compare_starts.same(self.read(), self.read(stop_block=False)))

    def test_a_refusal_by_another_guard_is_shown_and_still_a_refusal(self) -> None:
        old, new = self.read(), self.read(guard="other_guard")
        self.assertTrue(compare_starts.same(old, new))
        self.assertIn("| refused by key_guard | refused by other_guard |", compare_starts.report(old, new))

    def test_a_call_the_worker_never_made_fails_even_when_both_agree(self) -> None:
        self.calls.append({"hook": "late_guard.py", "tool": "Bash", "input": {"command": "never asked"}})
        self.assertFalse(compare_starts.same(self.read(), self.read()))


if __name__ == "__main__":
    unittest.main()
