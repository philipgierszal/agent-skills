from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "agent-instructions" / "install.py"
RULES = REPO / "agent-instructions" / "working-rules.md"
MODEL_GUIDE = REPO / "skills" / "token-usage-review" / "references" / "model-and-effort.md"
HOME_OF_PICKS = "`optiguard-procesy/docs/zasady.md` „Kto buduje i kto sprawdza”"
# A number of steps or turns set as a worker's limit; "no step cap" and measured run lengths are not limits.
STEP_LIMIT = re.compile(r"(?:about|~|at most|max(?:imum)?|after|cap:?)\s*<?\d+(?:\s*[-–]\s*\d+)?>?\s*(?:steps|turns)\b"
                        r"|step cap:\s*<?\d|at the (?:session's )?step cap", re.IGNORECASE)


def load():
    spec = importlib.util.spec_from_file_location("agent_instructions_install", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class WithBlockTests(unittest.TestCase):
    def setUp(self) -> None:
        self.m = load()

    def test_appends_block_and_keeps_own_text(self) -> None:
        out = self.m.with_block("# Mine\n\nkeep me\n", "rules v1")
        self.assertIn("keep me", out)
        self.assertIn("rules v1", out)
        self.assertTrue(out.index("keep me") < out.index(self.m.START))

    def test_rerun_replaces_only_the_block(self) -> None:
        once = self.m.with_block("# Mine\n", "rules v1")
        twice = self.m.with_block(once + "\nafter\n", "rules v2")
        self.assertNotIn("rules v1", twice)
        self.assertIn("rules v2", twice)
        self.assertIn("after", twice)
        self.assertEqual(twice.count(self.m.START), 1)

    def test_empty_file_gets_only_the_block(self) -> None:
        self.assertTrue(self.m.with_block("", "x").startswith(self.m.START))


class OneRuleTests(unittest.TestCase):
    """Owner, 2026-12-23: no step cap for workers anywhere, and the model picks live in one place."""

    def test_no_instruction_or_skill_sets_a_step_limit(self) -> None:
        found = []
        for path in [RULES, REPO / "README.md", *sorted((REPO / "skills").rglob("*.md"))]:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                forbids = re.search(r"\bnever\b|\bdoes not\b", line, re.IGNORECASE)  # "never hand over at about 100 steps"
                if STEP_LIMIT.search(line) and not forbids:
                    found.append(f"{path.relative_to(REPO).as_posix()}:{number}")
        self.assertEqual(found, [])

    def test_step_limit_pattern_knows_a_limit_from_a_measurement(self) -> None:
        for limit in ("about 50–80 steps", "Step cap: <50-80>.", "stop after 150 turns", "At the session's step cap, stop"):
            self.assertTrue(STEP_LIMIT.search(limit), limit)
        for other in ("There is no step cap", "runs over 200 steps took half", "a 500-step run costs about $30"):
            self.assertFalse(STEP_LIMIT.search(other), other)

    def test_working_rules_point_to_the_one_home_of_model_picks(self) -> None:
        text = RULES.read_text(encoding="utf-8")
        self.assertIn(HOME_OF_PICKS, text)
        self.assertIsNone(re.search(r"\b(?:Opus|Sonnet|Haiku|Fable)\b", text))

    def test_model_guide_yields_to_the_one_home(self) -> None:
        text = MODEL_GUIDE.read_text(encoding="utf-8")
        self.assertIn(HOME_OF_PICKS, text)
        self.assertNotIn("| Review of one diff (not the whole repo) | Sonnet", text)


if __name__ == "__main__":
    unittest.main()
