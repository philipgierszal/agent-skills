"""Offline checks of odoo-project's policy, read-back, health rules and HTTP replies (a real server on localhost)."""
from __future__ import annotations

import datetime as dt
import gzip
import html
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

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


# a script that opens Odoo; its opener is a fake that only says it was reached, so nothing leaves the process
SCRIPT_THAT_OPENS = """
import sys, types
sys.path.insert(0, %r)
import odoo_project as op
odoo = op.Odoo("https://example.odoo.com")
odoo.opener = types.SimpleNamespace(open=lambda *a, **k: sys.exit("REACHED"))
try:
    odoo.kw("project.task", "write", [1], {"name": "x"})
except op.OdooError as error:
    sys.exit("REFUSED" if "test run" in str(error) else str(error))
""" % str(SCRIPT.parent)
CASE = """
import os, subprocess, sys, unittest
class T(unittest.TestCase):
    def test_it(self):
        env = {k: v for k, v in os.environ.items() if k != "%s"}
        print(subprocess.run(%%s, env=env, capture_output=True, text=True).stderr)
"""


@unittest.skipUnless(Path("/proc/self/stat").exists(), "the parents are read from /proc")
class TestRunTree(unittest.TestCase):
    """Real process trees. This test is itself a test run, so each tree starts in a session of its own whose parent
    has ended (a double fork), without the mark."""

    def tree(self, *command, result="out.txt", **files):
        with tempfile.TemporaryDirectory() as folder:
            for name, text in {"job": SCRIPT_THAT_OPENS, **files}.items():
                (Path(folder) / (name + ".py")).write_text(text, encoding="utf-8")
            launcher = ("import os, subprocess, sys, time\n"
                        "if os.fork(): os._exit(0)\n"
                        "os.setsid()\n"
                        "while os.getppid() == int(sys.argv[1]): time.sleep(.01)\n"
                        "out = open('out.tmp', 'w')\n"
                        "subprocess.run(sys.argv[2:], stdout=out, stderr=out)\n"
                        "os.rename('out.tmp', 'out.txt')\n")
            env = {k: v for k, v in os.environ.items() if k != op.MARK}
            first = subprocess.Popen([sys.executable, "-c", "import subprocess, sys, os; subprocess.run([sys.executable, '-c', sys.argv[1], "
                                      "str(os.getpid()), *sys.argv[2:]])", launcher, *command], cwd=folder, env=env)
            first.wait(30)
            done, limit = Path(folder) / result, time.monotonic() + 60
            while not done.exists() and time.monotonic() < limit:
                time.sleep(.02)
            return done.read_text(encoding="utf-8")

    def test_a_script_started_by_a_test_is_refused_without_the_mark(self):
        case = CASE % op.MARK
        python = sys.executable
        for child in ([python, "job.py"], ["/bin/sh", "-c", "%s job.py; true" % python]):
            for start in (["-m", "unittest", "a_cases"], ["-X", "dev", "-m", "unittest", "a_cases"],
                          ["-W", "ignore", "-m", "unittest", "a_cases"], ["-c", "import unittest; unittest.main('a_cases')"],
                          ["a_cases.py"]):
                text = case % repr(child) + ("unittest.main()\n" if start == ["a_cases.py"] else "")
                said = self.tree(python, *start, a_cases=text)
                self.assertIn("REFUSED", said, (start, child))
                self.assertNotIn("REACHED", said, (start, child))

    def test_a_detached_script_is_refused_after_its_test_has_ended(self):
        """`( ... ) &` and `setsid -f` leave no parent to read: the test process itself must carry the mark, from its
        import of odoo_project and not only from its first connection."""
        late = ("import os, sys, time\n"
                "while os.path.exists('/proc/' + sys.argv[1]): time.sleep(.01)\n"
                "sys.stderr = open('late.tmp', 'w')\n"
                "import atexit; atexit.register(lambda: (sys.stderr.flush(), os.rename('late.tmp', 'late.txt')))\n"
                "import runpy\n"
                "try: runpy.run_path('job.py')\n"
                "except SystemExit as end: print(end, file=sys.stderr)\n")
        for shell in ("( %s late.py $0 & )", "setsid -f %s late.py $0"):
            case = ("import os, subprocess, sys, unittest\nsys.path.insert(0, %r)\nimport odoo_project\n"
                    "class T(unittest.TestCase):\n    def test_it(self):\n"
                    "        subprocess.run(['/bin/sh', '-c', %r, str(os.getpid())])\n" % (str(SCRIPT.parent), shell % sys.executable))
            said = self.tree(sys.executable, "-m", "unittest", "a_cases", result="late.txt", a_cases=case, late=late)
            self.assertIn("REFUSED", said, shell)

    def test_a_job_beside_tests_is_not_refused(self):
        """A hook or a scheduled shell line that runs tests and then a real job; a job that starts tests itself."""
        python, passing = sys.executable, "import unittest\nclass T(unittest.TestCase):\n    def test_it(self): pass\n"
        self.assertIn("REACHED", self.tree(python, "job.py"))
        self.assertIn("REACHED", self.tree("/bin/sh", "-c", "%s -m unittest a_cases; %s job.py" % (python, python), a_cases=passing))
        hook = "import subprocess, sys\nfor c in (['-m', 'unittest', 'a_cases'], ['job.py', 'a_cases.py']):\n    subprocess.run([sys.executable, *c])\n"
        self.assertIn("REACHED", self.tree(python, "hook.py", hook=hook, a_cases=passing))


class TestRunRefusal(unittest.TestCase):
    def test_a_test_run_never_reaches_a_real_odoo(self):
        for url in ("https://example.odoo.com", "https://odoo.example.org"):
            odoo, opened = op.Odoo(url), []
            odoo.opener = types.SimpleNamespace(open=lambda *a, **k: opened.append(a) or self.fail("opened"))
            with self.assertRaisesRegex(op.OdooError, "test run"):
                odoo.kw("project.task", "write", [1], {"name": "x"})
            self.assertEqual(opened, [])

    def test_the_command_lines_of_a_test_run(self):
        for line in ("python3 -m unittest x", "python3 -m pytest", "python3 /v/bin/pytest -q", "python3 scripts/a_cases.py",
                     "python3 -X dev -m unittest", "python3 -W ignore -m unittest x", "python3 -Xdev -Wignore -B -m unittest", "python3 -Bm unittest",
                     "python3 -munittest", "python3 --check-hash-based-pycs never -m pytest", "python3 -c import\tunittest;unittest.main('x')",
                     "python3 -m coverage run -m unittest", "python3 -m tests.test_x", "python3 a_sprawdzenia.py", "python3 tests/test_x.py"):
            self.assertTrue(op.started_as_tests(line.split(" ")), line)
        for line in ("python3 scripts/job.py --apply", "python3 -c 1", "python3", "python3 -", "python3 -m http.server", "python3 job.py a_cases.py",
                     "python3 -X dev job.py", "python3 -W ignore job.py -m unittest", "python3 job.py unittest", "python3 -m coverage run job.py"):
            self.assertFalse(op.started_as_tests(line.split(" ")), line)


class CompressedReplyTests(unittest.TestCase):
    """``Odoo.raw`` against a real HTTP server: the office line is slow, so large replies must travel compressed."""

    TEXT = json.dumps({"result": [{"id": n, "name": "Zażółć gęślą jaźń"} for n in range(500)]}, ensure_ascii=False)

    def setUp(self):
        packed = gzip.compress(self.TEXT.encode())
        replies = {"/gzip": (packed, "gzip"), "/plain": (self.TEXT.encode(), None),
                   "/truncated": (packed[:len(packed) // 2], "gzip"), "/not-gzip": (b"<html>proxy</html>", "gzip"),
                   "/corrupt": (packed[:10] + b"\xff" * 40 + packed[50:], "gzip")}
        self.seen = seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                sent = self.rfile.read(int(self.headers["Content-Length"]))
                seen.append((dict(self.headers.items()), sent))
                body, encoding = replies[self.path]
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                if encoding:
                    self.send_header("Content-Encoding", encoding)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.odoo = op.Odoo("http://127.0.0.1:%d" % server.server_port, timeout=10)

    def test_gzip_reply_is_asked_for_and_unpacked(self):
        text, _ = self.odoo.raw("/gzip", b"{}", {"Content-Type": "application/json", "X-Caller": "kept"})
        self.assertEqual(text, self.TEXT)
        headers, sent = self.seen[0]
        self.assertEqual((headers["Accept-Encoding"], headers["Content-Type"], headers["X-Caller"], sent),
                         ("gzip", "application/json", "kept", b"{}"))

    def test_callers_own_accept_encoding_wins(self):
        self.odoo.raw("/plain", b"{}", {"accept-encoding": "identity"})
        self.assertEqual(self.seen[0][0]["Accept-Encoding"], "identity")

    def test_plain_reply_is_unchanged(self):
        text, headers = self.odoo.raw("/plain", b"{}")
        self.assertEqual(text, self.TEXT)
        self.assertNotIn("Content-Encoding", headers)

    def test_call_reads_a_compressed_result(self):
        self.assertEqual(len(self.odoo.call("/gzip", {})), 500)

    def test_broken_gzip_is_a_clear_error(self):
        for path in ("/truncated", "/not-gzip", "/corrupt"):
            with self.subTest(path), self.assertRaisesRegex(op.OdooError, "broken gzip reply.*" + path):
                self.odoo.raw(path, b"{}")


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
                         '&lt;a href=&quot;javascript:alert(1)&quot;&gt;js&lt;/a&gt; <b>y</b></p>')
        self.assertEqual(op.rich_text('<a href="https://github.com/acme/a?b=1&c=2">l & m</a>', allowed),
                         '<p><a href="https://github.com/acme/a?b=1&amp;c=2">l &amp; m</a></p>')
        self.assertEqual(op.rich_text('<a href="https://github.com/acme/x">x</a>'), op.rich_text('<a href="https://github.com/acme/x">x</a>', ()))
        self.assertNotIn('<a ', op.rich_text('<a href="https://github.com/acme/x">x</a>'))

    def test_description_formats_the_same_simple_html_as_a_comment(self):
        text = ("<h3>Goal</h3>\n<p>One <b>card</b></p>\n<ul><li>a &amp; b</li></ul>\n"
                "<table><thead><tr><th>k</th></tr></thead><tbody><tr><td>v</td></tr></tbody></table>\n<h4>End</h4>")
        self.assertEqual(op.rich_text(text), "<div>%s</div>" % text.replace("\n", ""))
        self.assertEqual(op.rich_text(text), op.note_body(text))

    def test_plain_description_keeps_its_line_breaks(self):
        self.assertEqual(op.rich_text("Zażółć & co\n- <lane>: 2 < 3\n\nend"),
                         "<p>Zażółć &amp; co<br/>- &lt;lane&gt;: 2 &lt; 3<br/><br/>end</p>")

    def test_a_description_keeps_its_link_next_to_an_unclosed_tag(self):
        self.assertEqual(op.rich_text('raw <p> in <a href="https://example.com/x">x</a>', ("https://example.com/",)),
                         '<p>raw &lt;p&gt; in <a href="https://example.com/x">x</a></p>')

    def test_scripts_attributes_and_unsafe_links_stay_text_in_a_description(self):
        for text in ("<script>alert(1)</script>", '<p onclick="x()">y</p>', '<td style="x">y</td>',
                     '<a href="javascript:x()">y</a>', '<a href="https://evil.example/x"><b>y</b></a>'):
            with self.subTest(text=text):
                body = op.rich_text(text, ("https://example.com/",))
                self.assertNotRegex(body, r"<(script|a|td|p )")
                self.assertEqual(op.shown(body), re.sub("</?b>", "", text))


class UnknownTagTests(unittest.TestCase):
    """A tag the converter does not know is refused before any write: nobody reads raw tags on a card."""

    def run_main(self, *command):
        calls = []

        class Server:
            env_name, uid, url, login = "test", 14, "", "agent"

            def kw(self, model, method, *args, **kwargs):
                calls.append((method, args))
                values = args[0][0] if method == "create" else args[-1] if method == "write" else {}
                self.saved = values or getattr(self, "saved", {})
                return [5] if method == "create" else [dict(self.saved, id=5)]

        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "c.json"
            config.write_text(json.dumps({"environments": {}, "audit_log": folder + "/a.jsonl"}), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(op, "connect", lambda *_: Server()), redirect_stdout(out), redirect_stderr(err):
                code = op.main(["--config", str(config), "--owner-approved", "yes", *command])
        return code, err.getvalue(), calls

    def test_a_project_with_its_own_card_command_refuses_a_bare_task(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "c.json"
            config.write_text(json.dumps({"environments": {}, "audit_log": folder + "/a.jsonl",
                                          "task_commands": {"4": "python3 card.py save"}}), encoding="utf-8")
            for project, code in (("4", 2), ("5", 0)):
                err = io.StringIO()
                with mock.patch.object(op, "connect"), mock.patch.object(op, "write", return_value=7) as write, redirect_stdout(io.StringIO()), redirect_stderr(err):
                    self.assertEqual(op.main(["--config", str(config), "create-task", "--project", project, "--name", "n"]), code)
                self.assertEqual("python3 card.py save" in err.getvalue(), code == 2)
                self.assertEqual(write.called, code == 0)

    COMMANDS = (("create-task", "--project", "4", "--name", "n", "--description"),
                ("update-task", "--task", "5", "--description"), ("comment", "--task", "5", "--body"),
                ("status", "--project", "4", "--name", "n", "--status", "on_track", "--progress", "1", "--body"),
                ("project-settings", "--project", "4", "--description"))

    def test_every_text_command_refuses_and_names_the_tag(self):
        for command in self.COMMANDS:
            for text, tag in (("<div><p>x</p></div>", "<div>"), ("<h1>x</h1>", "<h1>"), ("a <IMG src='x'> b", "<img>"),
                              ("<card>x</card>", "<card>")):
                with self.subTest(command=command[0], text=text):
                    code, err, calls = self.run_main(*command, text)
                    self.assertEqual((code, calls), (2, []))
                    self.assertIn(tag, err)
                    self.assertIn("allowed tags", err)

    def test_every_description_is_written_formatted(self):
        for command in self.COMMANDS:
            if command[0] == "comment":
                continue
            with self.subTest(command=command[0]):
                code, err, calls = self.run_main(*command, "<h3>Goal</h3><p>x</p>")
                self.assertEqual((code, err), (0, ""))
                self.assertIn("<div><h3>Goal</h3><p>x</p></div>", str(calls))

    def test_a_placeholder_and_code_are_no_unknown_tag(self):
        for text in ("report of <lane>, 2 < 3", "<p>see <code>&lt;div&gt;</code></p>", "<script>x</script>"):
            op.refuse_unknown_tags(text)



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


class RequestTimeTests(unittest.TestCase):
    """create-task keeps when the work was asked for, and says when the task was made after its work began."""

    def create(self, *argv):
        notes = {}

        class Tasks:
            env_name, uid, url, login = "test", 14, "", "agent"

            def kw(self, model, method, *args, **kwargs):
                if method == "message_post":
                    notes[814] = kwargs["body"]
                    return [814]
                if model == "mail.message":
                    return [{"id": 814, "body": notes[814]}]
                return [5] if method == "create" else [{"id": 5, "name": "n", "project_id": [4, "P"]}]

        with tempfile.TemporaryDirectory() as folder:
            config, log = Path(folder) / "c.json", Path(folder) / "a.jsonl"
            config.write_text(json.dumps({"environments": {}, "audit_log": str(log)}), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(op, "connect", lambda *_: Tasks()), redirect_stdout(out), redirect_stderr(err):
                code = op.main(["--config", str(config), "create-task", "--project", "4", "--name", "n", *argv])
            rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        return code, json.loads(out.getvalue()), notes.get(814), rows

    def test_the_time_of_the_request_is_noted_and_audited(self):
        code, out, note, rows = self.create("--asked-at", "2026-12-01T09:30+01:00")
        asked = op.moment("2026-12-01T09:30+01:00")
        self.assertEqual((code, out["task"], out["asked_at"], out["made_after_start"], note), (0, 5, asked, False, "<p>Asked at: %s</p>" % asked))
        self.assertEqual((rows[-1]["action"], rows[-1]["ids"], rows[-1]["values"]["asked_at"]), ("task_request_time", [5], asked))

    def test_a_task_made_after_its_work_began_is_marked(self):
        _code, out, note, rows = self.create("--asked-at", "2026-12-01T09:30", "--work-started", "2026-12-01T09:50")
        self.assertTrue(out["made_after_start"] and rows[-1]["values"]["made_after_start"])
        self.assertIn("Work began before this task was made", note)

    def test_without_a_time_nothing_is_guessed(self):
        code, out, note, _rows = self.create()
        self.assertEqual((code, out, note), (0, {"task": 5}, None))

    def test_a_day_without_an_hour_and_a_future_time_are_refused(self):
        for wrong in ("2026-12-01", "2999-01-01T10:00", "today"):
            with self.subTest(wrong), self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                self.create("--asked-at", wrong)


class CommentReadBackTests(unittest.TestCase):
    """The comment command says what Odoo stored: one line and exit 0, or exit 1 when the text is not there."""

    def run_comment(self, body, stored=None):
        """main() against an in-memory chatter; ``stored`` replaces what Odoo keeps (a lost or cut comment)."""
        chatter = {}

        class Chatter:
            env_name, uid, url, login = "test", 14, "", "agent"

            def kw(self, model, method, *args, **kwargs):
                if method == "message_post":
                    chatter[814] = kwargs["body"] if stored is None else stored
                    return [814]
                return [{"id": i, "body": chatter[i]} for i in args[0] if chatter[i] is not False]

        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "c.json"
            config.write_text(json.dumps({"environments": {}, "audit_log": folder + "/a.jsonl"}), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(op, "connect", lambda *_: Chatter()), redirect_stdout(out), redirect_stderr(err):
                code = op.main(["--config", str(config), "comment", "--task", "5", "--body", body])
            log = Path(folder) / "a.jsonl"
            read_back = json.loads(log.read_text(encoding="utf-8"))["readback_ok"] if log.exists() else None
        return code, out.getvalue(), err.getvalue(), chatter.get(814), read_back

    def test_a_saved_comment_prints_one_line_with_the_id_and_the_text_read_back(self):
        code, out, _err, body, ok = self.run_comment("Zażółć & <tor>\ndrugi wiersz")
        self.assertEqual((code, out, ok), (0, "COMMENT_SAVED 814 Zażółć & <tor> drugi wiersz\n", True))
        self.assertEqual(body, "<p>Zażółć &amp; &lt;tor&gt;<br/>drugi wiersz</p>")

    def test_a_lost_or_cut_comment_exits_1(self):
        for stored in (False, "", "<p>Zażółć</p>"):
            with self.subTest(stored=stored):
                code, out, err, _body, ok = self.run_comment("Zażółć gęślą jaźń", stored)
                self.assertEqual((code, out, ok), (1, "", False))
                self.assertIn("COMMENT_NOT_SAVED 814", err)

    def test_an_empty_comment_is_refused_before_it_is_posted(self):
        code, out, err, body, ok = self.run_comment("<p> </p>")
        self.assertEqual((code, out, body, ok), (2, "", None, None))
        self.assertIn("empty comment", err)

    def test_simple_html_becomes_formatting(self):
        code, out, _err, body, _ok = self.run_comment(
            '<p>Stan: <b>gotowe</b></p>\n<ul><li>a &amp; b</li><li><a href="https://example.com/x?a=1&amp;b=2">log</a></li></ul>')
        self.assertEqual(body, '<div><p>Stan: <b>gotowe</b></p><ul><li>a &amp; b</li><li>'
                               '<a href="https://example.com/x?a=1&amp;b=2">log</a></li></ul></div>')
        self.assertEqual((code, out), (0, "COMMENT_SAVED 814 Stan: gotowe a & b log\n"))

    def test_other_html_stays_text(self):
        for body in ("<script>alert(1)</script>", '<b onclick="x()">y</b>', '<a href="javascript:x()">y</a>',
                     "use <b> for bold", "<b><i>x</b></i>"):
            with self.subTest(body=body):
                code, out, _err, stored, _ok = self.run_comment(body)
                self.assertEqual((code, stored), (0, "<p>%s</p>" % html.escape(body)))
                self.assertEqual(out, "COMMENT_SAVED 814 %s\n" % body)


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

