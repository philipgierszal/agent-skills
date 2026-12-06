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

    def test_description_keeps_only_allowlisted_links(self):
        allowed = ("https://github.com/acme/",)
        text = ('x <a href="https://github.com/acme/repo/commit/1">commit</a> · '
                '<a href="https://github.com/acme.evil.example/x">bad</a> · '
                '<a href="javascript:alert(1)">js</a> <b>y</b>')
        self.assertEqual(op.rich_text(text, allowed),
                         '<p>x <a href="https://github.com/acme/repo/commit/1">commit</a> · '
                         '&lt;a href=&quot;https://github.com/acme.evil.example/x&quot;&gt;bad&lt;/a&gt; · '
                         '&lt;a href=&quot;javascript:alert(1)&quot;&gt;js&lt;/a&gt; &lt;b&gt;y&lt;/b&gt;</p>')
        self.assertEqual(op.rich_text('<a href="https://github.com/acme/a?b=1&c=2">l & m</a>', allowed),
                         '<p><a href="https://github.com/acme/a?b=1&amp;c=2">l &amp; m</a></p>')
        self.assertEqual(op.rich_text('<a href="https://github.com/acme/x">x</a>'), op.rich_text('<a href="https://github.com/acme/x">x</a>', ()))
        self.assertNotIn('<a ', op.rich_text('<a href="https://github.com/acme/x">x</a>'))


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



class OutputAndAuditTests(unittest.TestCase):
    """Z-1014 / Z-1015: errors are JSON with exit 2 on any console encoding; refusals reach the audit log."""

    def run_script(self, *argv, env_extra=None):
        import os
        import subprocess
        import sys

        env = {**os.environ, "PYTHONIOENCODING": "cp1252", **(env_extra or {})}
        env.pop("PYTHONUTF8", None)
        return subprocess.run([sys.executable, str(SCRIPT), *argv], capture_output=True, env=env)

    def test_polish_error_is_json_exit_2_on_cp1252(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "c.json"
            path.write_text(json.dumps({"environments": {"staging": {}}}), encoding="utf-8")
            result = self.run_script("--config", str(path), "--env", "żółw", "whoami")
        self.assertEqual(result.returncode, 2, result.stderr.decode("utf-8", "replace"))
        self.assertIn("żółw", json.loads(result.stderr.decode("utf-8"))["error"])

    def test_unexpected_error_is_json_exit_2(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "c.json"
            path.write_text(json.dumps({"environments": {"x": {"url": "http://127.0.0.1:9", "db": "d",
                            "credential": {"provider": "env", "login_var": "NO_SUCH_VAR_L",
                                           "password_var": "NO_SUCH_VAR_P"}}}}), encoding="utf-8")
            result = self.run_script("--config", str(path), "--env", "x", "whoami")
        self.assertEqual(result.returncode, 2)
        self.assertIn("error", json.loads(result.stderr.decode("utf-8")))

    def test_refusal_is_audited(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "audit.jsonl"
            config = {"policy": dict(op.POLICY), "audit_log": str(log)}
            odoo = Namespace(env_name="production", uid=14)
            with self.assertRaises(op.OdooError):
                op.guard(config, "project_create", None, odoo=odoo)
            row = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((row["action"], row["refused"]), ("project_create", True))

    def test_denied_action_is_audited(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "audit.jsonl"
            config = {"policy": {**op.POLICY, "time_log": "deny"}, "audit_log": str(log)}
            with self.assertRaises(op.OdooError):
                op.guard(config, "time_log", "yes", odoo=Namespace(env_name="production", uid=14))
            row = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((row["action"], row["refused"]), ("time_log", True))


class HealthStateTests(unittest.TestCase):
    """Z-1015: a task in progress while its stage is a backlog stage is a mismatch."""

    def test_state_stage_mismatch(self):
        rows = [task(stage_id=[1, "Do zrobienia"], state="03_approved")]
        clean = [task(stage_id=[1, "Do zrobienia"], state="01_in_progress")]  # Odoo's default state, not a mismatch
        self.assertEqual(op.task_findings(clean, LIMITS, TODAY, {"Do zrobienia"}), [])
        whats = [what for _level, _where, what in op.task_findings(rows, LIMITS, TODAY, {"Do zrobienia"})]
        self.assertTrue(any("stage" in what for what in whats), whats)

    def test_policy_has_archive_and_members(self):
        self.assertEqual(op.POLICY["task_archive"], "auto")
        self.assertEqual(op.POLICY["project_archive"], "owner")
        self.assertEqual(op.POLICY["member_change"], "owner")

if __name__ == "__main__":
    unittest.main()

