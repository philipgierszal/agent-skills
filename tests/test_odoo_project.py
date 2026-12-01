"""Offline checks of odoo-project's policy, read-back comparison and health rules (no network, no stand-ins)."""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "odoo-project" / "scripts" / "odoo_project.py"
SPEC = importlib.util.spec_from_file_location("odoo_project", SCRIPT)
op = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(op)
TODAY = dt.date(2026, 12, 1)
LIMITS = dict(op.LIMITS)


def task(**fields):
    row = {"id": 1, "name": "t", "stage_id": [3, "W toku"], "state": "01_in_progress", "user_ids": [7],
           "date_deadline": False, "write_date": "2026-11-30 10:00:00"}
    row.update(fields)
    return row


class PolicyTests(unittest.TestCase):
    def config(self, policy):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "c.json"
            path.write_text(json.dumps({"policy": policy, "environments": {}}), encoding="utf-8")
            return op.load_config(path)

    def test_delete_cannot_be_enabled(self):
        self.assertEqual(self.config({"delete": "auto"})["policy"]["delete"], "deny")

    def test_owner_actions_need_the_owners_words(self):
        config = self.config({})
        with self.assertRaises(op.OdooError):
            op.guard(config, "project_create", None)
        self.assertEqual(op.guard(config, "project_create", "owner: yes, create it"), "owner")

    def test_unknown_action_is_denied(self):
        with self.assertRaises(op.OdooError):
            op.guard(self.config({}), "invoice_post", "yes")


class ReadBackTests(unittest.TestCase):
    def test_many2one_and_many2many(self):
        self.assertTrue(op.same(5, [5, "Name"]))
        self.assertTrue(op.same([(6, 0, [3, 2])], [2, 3]))
        self.assertFalse(op.same([(6, 0, [3])], [2, 3]))

    def test_date_into_datetime(self):
        self.assertTrue(op.same("2026-12-05", "2026-12-05 00:00:00"))
        self.assertFalse(op.same("2026-12-05", "2026-12-06 00:00:00"))

    def test_task_values_quote_html_and_replace_sets(self):
        args = Namespace(name="Do <x>", project=4, stage=None, deadline=None, milestone=None, parent=None,
                         priority=None, description="a <b>\nc", assignee=[7, 7], tag=None, depends_on=None)
        values = op.task_values(args)
        self.assertEqual(values["user_ids"], [(6, 0, [7])])
        self.assertEqual(values["description"], "<p>a &lt;b&gt;<br/>c</p>")


class HealthTests(unittest.TestCase):
    def test_clean_task_has_no_findings(self):
        self.assertEqual(op.task_findings([task()], LIMITS, TODAY, set()), [])

    def test_owner_deadline_and_waiting(self):
        rows = [task(user_ids=[]), task(date_deadline="2026-11-20 00:00:00"),
                task(state="04_waiting_normal", write_date="2026-11-20 00:00:00")]
        whats = [what for _level, _where, what in op.task_findings(rows, LIMITS, TODAY, set())]
        self.assertIn("no owner", whats)
        self.assertTrue(any("deadline" in what for what in whats))
        self.assertTrue(any("dependency" in what for what in whats))

    def test_wip_limit_skips_backlog(self):
        rows = [task(id=i) for i in range(4)]
        self.assertTrue(op.task_findings(rows, LIMITS, TODAY, set()))
        backlog = [task(id=i, stage_id=[1, "Do zrobienia"]) for i in range(4)]
        self.assertEqual(op.task_findings(backlog, LIMITS, TODAY, {"Do zrobienia"}), [])

    def test_rag_from_rules(self):
        project = {"milestones": [{"id": 1, "name": "Gate", "deadline": "2026-11-01", "is_reached": False}],
                   "updates": [{"date": "2026-11-30"}], "allow_task_dependencies": True, "allow_milestones": True}
        self.assertEqual(op.rag(op.project_findings(project, LIMITS, TODAY)), "off_track")
        project["milestones"] = []
        project["updates"] = []
        self.assertEqual(op.rag(op.project_findings(project, LIMITS, TODAY)), "at_risk")
        project["updates"] = [{"date": "2026-11-30"}]
        self.assertEqual(op.rag(op.project_findings(project, LIMITS, TODAY)), "on_track")


if __name__ == "__main__":
    unittest.main()
