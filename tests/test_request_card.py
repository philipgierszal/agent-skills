from __future__ import annotations

import contextlib
import copy
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "request-to-card" / "scripts" / "request_card.py"
spec = importlib.util.spec_from_file_location("request_card", SCRIPT)
request_card = importlib.util.module_from_spec(spec)
spec.loader.exec_module(request_card)

LINK = "https://tracker.example/1"


def filled(kind: str = "error") -> dict:
    """A complete request file, made from the empty one so that a new required field shows up here."""
    file = request_card.blank(kind)
    file["author"] = "writer"
    file["source"] |= {"words": "The printed price is wrong", "channel": "chat", "said_by": "warehouse", "when": "2026-12-01 09:15", "link": LINK}
    file["already"] |= {"searched": "price, label", "existing_card": "none", "process_page": LINK, "process_says": "the price list decides",
                        "production_says": "still wrong", "read_at": "2026-12-01 10:00"}
    file["card"] |= {"title": "Labels show the price of the day", "who": "Warehouse", "today": "Yesterday's price", "change": "Today's price",
                     "proof": "The next label is right", "department": "Logistics", "step": "Print the label", "risk": "low",
                     "undo": "Put the old layout back", "estimate": "1 hour",
                     "done_when": [{"result": "The label is right", "check": "print label 7"}]}
    file["questions"] = [{"question": "Which price?", "to": "owner", "about": "function", "options": ["today", "order"], "changes": "the field we read",
                          "asked": "2026-12-01", "answer": "today", "answered_by": "owner"}]
    file["quality"] = {name: {"met": True, "gap": "", "closed_by": ""} for name in request_card.LISTS["quality"]}
    row = {"name": "Label", "link": "", "today": "old price", "after": "new price"}
    file["analysis"] |= {"example": {"record": "Label 7", "link": LINK, "shows": "price of 30 November", "read_at": "2026-12-01"},
                         "cause": "The layout reads the order", "native_has": "price lists", "native_missing": "nothing on the label",
                         "touches": {"screens": [row], "data": "only read", "connections": "none used", "roles": "same people"}}
    file["analysis"]["extra"] = {key: f"known, {LINK}" for key in request_card.LISTS["kinds"][kind]["extra"]}
    if kind == "feature":
        file["card"]["not_covered"] = ["Labels printed last week"]
        file["business"] |= {"step": "Print the label", "role": "warehouse", "today": "reads the price from the order", "target": "reads today's price",
                             "scale": {"count": "40 labels", "period": "a day", "cost": "2 wrong labels a week", "read_from": LINK, "read_at": "2026-12-01"},
                             "examples": [{"record": "Label 7", "link": LINK, "shows": "price of 30 November"}]}
        file["system"] |= {"native_shown": LINK, "chosen": "price list", "chosen_by": f"owner, {LINK}",
                           "options": [{"name": "price list", "pros": "native", "cons": "one more read"}, {"name": "copy on the order", "pros": "fast", "cons": "gets old"}]}
    return file


def larger() -> dict:
    """A new function that changes data and a connection: the full analysis is asked for."""
    file = filled("feature")
    row = {"name": "Price on the label", "link": "", "today": "copied once", "after": "read each time"}
    file["analysis"]["touches"] |= {"data": [row], "connections": [row]}
    file["business"] |= {"rules": ["The price of the print day counts"],
                         "examples": [{"record": f"Label {number}", "link": LINK, "shows": "an old price"} for number in (7, 8, 9)]}
    file["system"] |= {"old_system_off": "nothing, the price list lives here", "performance": "40 labels a day, under a second each",
                       "test_plan": "labels 7, 8 and 9 as the warehouse", "risks": ["a label without a price list"],
                       "integration": {"data_owner": "this system", "direction": "none goes out", "on_refusal": "the label says that no price was found"}}
    return file


FIVE = [f"Which field holds the price ({number})? => What changes, data" for number in range(5)]


class RequestCardTests(unittest.TestCase):
    def run_command(self, file: object, command: str, *options: str) -> tuple[int, str, str, dict]:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "request.json"
            path.write_text(json.dumps(file), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = request_card.main([command, str(path), *options])
            return code, out.getvalue(), err.getvalue(), json.loads(path.read_text(encoding="utf-8"))

    def refused(self, file: dict, reason: str) -> None:
        code, out, err, _ = self.run_command(file, "card")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("NO CARD", err)
        self.assertIn(reason, err)

    def ready(self, file: dict, by: str = "reader", verdict: str = "pass") -> tuple[int, str, str, dict]:
        return self.run_command(file, "ready", "--by", by, "--verdict", verdict, "--note", "opened label 7")

    def test_every_kind_has_a_complete_file(self) -> None:
        for kind in request_card.LISTS["kinds"]:
            with self.subTest(kind=kind):
                code, out, err, _ = self.run_command(filled(kind), "card")
                self.assertEqual((code, err), (0, ""))
                self.assertNotIn("{{", out)
                for text in ("The printed price is wrong", LINK, "Yesterday's price", "Which price? **today**"):
                    self.assertIn(text, out)

    def test_no_card_without_a_source(self) -> None:
        for key in request_card.SECTIONS["source"]:
            file = filled()
            file["source"][key] = " "
            with self.subTest(key=key):
                self.refused(file, f"source: {key}")
        file = filled()
        del file["source"]
        self.refused(file, "source: words")
        file = filled()
        file["source"]["link"] = "the chat"
        self.refused(file, "source: link is not an address")

    def test_no_card_without_a_kind_from_the_list(self) -> None:
        for kind in ("", "task", None, ["error"]):
            with self.subTest(kind=kind):
                self.refused(filled() | {"kind": kind}, "kind: one of")

    def test_a_question_an_order_and_an_outage_get_no_card(self) -> None:
        for kind in request_card.LISTS["no_card"]:
            with self.subTest(kind=kind):
                self.refused(filled() | {"kind": kind}, f"kind: {kind} gets no card")

    def test_no_card_without_an_analysis(self) -> None:
        file = filled()
        del file["analysis"]
        self.refused(file, "analysis: cause")
        for key in ("cause", "native_has", "native_missing"):
            file = filled()
            file["analysis"][key] = "TBD"
            with self.subTest(key=key):
                self.refused(file, f"analysis: {key}")
        for key in ("record", "link", "shows", "read_at"):
            file = filled()
            file["analysis"]["example"][key] = ""
            with self.subTest(key=key):
                self.refused(file, f"analysis: example, {key}")
        for name in request_card.LISTS["touches"]:
            for value in ("", [], [{"name": "Label", "today": "", "after": "new"}], None):
                file = filled()
                file["analysis"]["touches"][name] = value
                with self.subTest(touches=name, value=value):
                    self.refused(file, f"analysis: {name}")

    def test_each_kind_asks_for_its_own_facts(self) -> None:
        for kind, entry in request_card.LISTS["kinds"].items():
            for key in entry["extra"]:
                file = filled(kind)
                file["analysis"]["extra"][key] = ""
                with self.subTest(kind=kind, key=key):
                    self.refused(file, f"analysis: {key}")

    def test_an_open_question_or_an_open_card_stops_it(self) -> None:
        file = filled()
        file["questions"][0]["answer"] = ""
        self.refused(file, "question 1: no answer yet")
        file = filled()
        file["questions"][0]["options"] = ["today"]
        self.refused(file, "question 1: 2-4 options")
        file = filled()
        file["questions"].append(file["questions"][0] | {"asked": "2026-12-02"})
        self.refused(file, "all are asked at once")
        self.refused(filled() | {"blocked_by": [LINK]}, f"blocked by {LINK}")

    def test_a_card_has_one_to_three_checked_points(self) -> None:
        for count in (0, 4):
            file = filled()
            file["card"]["done_when"] *= count
            with self.subTest(count=count):
                self.refused(file, "1-3 points")
        file = filled()
        file["card"]["done_when"][0]["check"] = ""
        self.refused(file, "done_when 1, check")

    def test_the_top_is_short_and_has_no_machine_words(self) -> None:
        for key, limit in request_card.LISTS["top"]["limits"].items():
            file = filled()
            target = file["analysis"]["example"] if key in ("shows", "record") else file["card"]
            target[key] = "a" * (limit + 1)
            with self.subTest(key=key):
                self.refused(file, f"top: {key} has {limit + 1} characters, at most {limit}")
        for words in ("works since 08:45", "see scripts/run.py", "the LANE is GREEN", "asked by os-016", "order-labels-2026-12-27 repairs it"):
            for key in ("title", "who", "today", "change", "proof"):
                file = filled()
                file["card"][key] = words
                with self.subTest(words=words, key=key):
                    self.refused(file, f"top: {key}, ")
        file = filled()
        file["analysis"]["example"] |= {"record": "WZ-00398", "shows": "WZ-00398 with padlock KD-WA-111 was refused on 22 December"}
        self.assertEqual(self.run_command(file, "card")[0], 0)

    def test_a_list_given_as_text_is_refused(self) -> None:
        file = filled()
        file["questions"][0]["options"] = "yes"
        self.refused(file, "question 1: 2-4 options")
        self.refused(filled() | {"blocked_by": LINK}, "blocked_by: a list")

    def test_a_wrong_shape_is_a_gap_and_never_a_crash(self) -> None:
        for section, key, value, reason in (
            ("card", "not_covered", "Labels printed last week", "card: not_covered is a list of sentences"),
            ("card", "done_when", [{"result": "right", "check": "print"}, "stock is right"], "done_when 2: not a point"),
            (None, "assumed", "price is net", "assumed: a list of sentences"),
            (None, "questions", ["Which price?", filled()["questions"][0]], "question 1: not a question"),
        ):
            file = filled()
            (file[section] if section else file)[key] = value
            with self.subTest(key=key):
                self.refused(file, reason)
        file = filled()
        file["analysis"]["touches"]["screens"][0]["link"] = "Inventory > Labels"
        self.refused(file, "analysis: screens, link is not an address")
        self.assertEqual(self.run_command(filled() | {"kind": " error "}, "card")[0], 0)

    def test_a_time_later_than_the_clock_is_refused(self) -> None:
        for place, key in (("source", "when"), ("already", "read_at"), ("example", "read_at"), ("question", "asked")):
            for later in ("2999-01-01", "2999-01-01 10:00"):
                file = filled()
                holder = {"example": file["analysis"]["example"], "question": file["questions"][0]}.get(place) or file[place]
                holder[key] = later
                with self.subTest(place=place, later=later):
                    self.refused(file, f"later than the clock: {later}")

    def test_a_time_is_a_real_one_in_any_iso_form(self) -> None:
        for wrong in ("2026-02-31", "2026-00-00 10:00", "2026-12-01 25:00", "2026-12-01 soon"):
            file = filled()
            file["already"]["read_at"] = wrong
            with self.subTest(wrong=wrong):
                self.refused(file, "read_at is a date, YYYY-MM-DD")
        now = request_card.datetime.datetime.now().astimezone()
        for right in (now.isoformat(), now.strftime("%Y-%m-%dT00:00"), now.strftime("%Y-%m-%d 0:00"), now.strftime("%Y-%m-%d")):
            file = filled()
            file["already"]["read_at"] = right
            with self.subTest(right=right):
                self.assertEqual(self.run_command(file, "card")[0], 0)

    def test_nothing_is_dropped_without_a_word(self) -> None:
        def changed(change) -> dict:
            file = filled()
            change(file)
            return file
        same = dict.fromkeys(request_card.LISTS["touches"], "same as today")
        for change, reason in (
            (lambda f: f.pop("blocked_by"), "blocked_by: a list"),
            (lambda f: f["card"].update(not_covered=["TBD"]), "not_covered is a list of sentences"),
            (lambda f: f["analysis"].update(touches=same), "analysis: nothing changes"),
            (lambda f: f["analysis"]["touches"]["screens"].append("a new warning"), "analysis: screens, a row is not a row"),
            (lambda f: f["questions"][0]["options"].append(None), "question 1: 2-4 options"),
            (lambda f: f.update(ready="pass"), "ready: written by hand"),
            (lambda f: f.update(done="yes"), "done: written by hand"),
            (lambda f: f.update(done={"proofs": "all"}), "done: written by hand"),
        ):
            with self.subTest(reason=reason):
                self.refused(changed(change), reason)

    def test_the_record_hides_nothing(self) -> None:
        file = filled()
        file["analysis"]["example"]["record"] = "LANE GREEN " + "a" * 60
        self.refused(file, "top: record, a machine word")
        self.refused(file, "top: record has 71 characters")
        file = filled()
        file["analysis"]["example"]["record"] = "12"
        file["card"]["today"] = "stops at 12:30"
        self.refused(file, "top: today, a clock time: 12:30")

    def test_a_placeholder_is_not_an_address(self) -> None:
        for link in ("https://...", "https://TODO", "http://-"):
            file = filled()
            file["source"]["link"] = link
            with self.subTest(link=link):
                self.refused(file, "source: link is not an address")
        file = filled("process")
        file["analysis"]["extra"]["decided_by"] = "the owner"
        self.refused(file, "analysis: decided_by has no link")

    def test_a_failed_text_cannot_pass_unchanged(self) -> None:
        file = self.ready(filled(), verdict="fail")[3]
        self.assertIn("failed this same text", self.ready(file)[2])
        file["card"]["change"] = "Another price"
        self.assertEqual(self.ready(file)[0], 0)

    def test_half_an_emoji_can_be_recorded(self) -> None:
        file = filled()
        file["source"]["words"] = "wrong price \ud83d"
        self.assertEqual(self.ready(file)[0], 0)

    def test_a_number_is_a_fact(self) -> None:
        file = filled("data")
        file["analysis"]["extra"]["record_count"] = 12
        self.assertIn("- Record count: 12", self.run_command(file, "card")[1])

    def test_a_bar_does_not_break_the_table(self) -> None:
        file = filled()
        file["card"]["step"] = "Pick | Pack"
        self.assertIn(f"| Process step | [Pick \\| Pack]({LINK}) |", self.run_command(file, "card")[1])

    def test_the_reader_sees_what_the_author_found(self) -> None:
        out = self.run_command(filled(), "card")[1]
        for fact in ("price, label", "the price list decides", "still wrong", "2026-12-01 10:00", "today / order", "the field we read"):
            with self.subTest(fact=fact):
                self.assertIn(fact, out)

    def test_polish_letters_print_on_an_old_console(self) -> None:
        file = filled()
        file["source"]["words"] = "Etykieta ma złą cenę"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "request.json"
            path.write_text(json.dumps(file), encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPT), "card", str(path)], capture_output=True, check=False,
                                    env=os.environ | {"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"})
        self.assertEqual(result.returncode, 0)
        self.assertIn("Etykieta ma złą cenę", result.stdout.decode("utf-8"))

    def test_what_is_left_out_is_on_the_card(self) -> None:
        file = filled()
        file["card"]["not_covered"] = ["Labels printed last week"]
        self.assertIn("## Not covered\n\n- Labels printed last week", self.run_command(file, "card")[1])

    def test_the_author_cannot_say_that_it_can_start(self) -> None:
        for by in ("writer", " Writer ", ""):
            with self.subTest(by=by):
                code, _, err, file = self.ready(filled(), by=by)
                self.assertEqual(code, 1)
                self.assertIn("other than the author", err)
                self.assertNotIn("ready", file)

    def test_a_verdict_counts_only_for_the_text_that_was_read(self) -> None:
        code, _, _, file = self.ready(filled())
        self.assertEqual(code, 0)
        self.assertIn("- [x] A reader who did not write the card says it can start: yes, reader", self.run_command(file, "card")[1])
        changed = copy.deepcopy(file)
        changed["card"]["change"] = "Another price"
        self.assertIn("says it can start: not yet", self.run_command(changed, "card")[1])
        failed = self.ready(filled(), verdict="fail")[3]
        self.assertIn("says it can start: not yet", self.run_command(failed, "card")[1])

    def test_done_needs_a_passed_card_and_a_proof_for_each_point(self) -> None:
        proof = ("--by", "checker", "--built-by", "builder", "--proof", f"1={LINK}", "--first-use", LINK)
        self.assertIn("never passed", self.run_command(filled(), "done", *proof)[2])
        file = self.ready(filled())[3]
        self.assertIn("point 1 has no link", self.run_command(file, "done", "--by", "checker", "--built-by", "builder", "--first-use", LINK)[2])
        self.assertIn("first real use", self.run_command(file, "done", "--by", "checker", "--built-by", "builder", "--proof", f"1={LINK}", "--first-use", "soon")[2])
        self.assertIn("other than the author", self.run_command(file, "done", "--by", "writer", *proof[2:])[2])
        self.assertIn("other than the builder", self.run_command(file, "done", "--by", "checker", "--built-by", "Checker", *proof[4:])[2])
        code, _, _, file = self.run_command(file, "done", *proof)
        self.assertEqual(code, 0)
        out = self.run_command(file, "card")[1]
        self.assertIn(f"1. [x] The label is right. Check: print label 7. Proof: {LINK}", out)
        file["card"] |= {"actual": "3 hours", "due": "2026-12-05"}
        out = self.run_command(file, "card")[1]
        self.assertIn("1. [x] The label is right", out)
        self.assertIn("Actual: 3 hours", out)
        failed = self.ready(file, verdict="fail")[3]
        self.assertIn("1. [ ] The label is right", self.run_command(failed, "card")[1])
        file["card"]["change"] = "Another price"
        self.assertIn("1. [ ] The label is right", self.run_command(file, "card")[1])

    def test_a_site_may_bring_its_own_layout(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            layout = Path(folder) / "layout.md"
            layout.write_text("{{who}}: {{change}}", encoding="utf-8")
            self.assertEqual(self.run_command(filled(), "card", "--template", str(layout))[1], "Warehouse: Today's price\n")
            layout.write_text("{{ who }}", encoding="utf-8")
            self.assertEqual(self.run_command(filled(), "card", "--template", str(layout))[1], "Warehouse\n")
            for name in ("colour", "due-date"):
                layout.write_text("{{" + name + "}}", encoding="utf-8")
                code, _, err, _ = self.run_command(filled(), "card", "--template", str(layout))
                self.assertEqual(code, 2)
                self.assertIn(f"unknown fields: {name}", err)

    def test_the_words_get_a_score_and_every_gap_is_closed(self) -> None:
        file = filled()
        self.assertEqual(request_card.score(file), 5)
        file["quality"]["checkable"] = {"met": False, "gap": "", "closed_by": ""}
        self.refused(file, "quality: checkable, say what is missing")
        file["quality"]["checkable"]["gap"] = "no record named"
        self.refused(file, "quality: checkable, closed_by is one of found, question, assumed, split")
        file["quality"]["checkable"]["closed_by"] = "found"
        self.assertEqual((self.run_command(file, "check")[0], request_card.score(file)), (0, 4))
        self.assertIn("4 of 5 as it was said. Missing then: checkable: no record named (found).", self.run_command(file, "card")[1])
        file["quality"]["complete"]["met"] = "yes"
        self.refused(file, "quality: complete, true or false")
        file = filled()
        file["quality"]["one_thing"], file["questions"] = {"met": False, "gap": "two results", "closed_by": "question"}, []
        self.refused(file, "quality: a gap is closed by a question, and no question is written")

    def test_at_most_five_questions_and_the_owner_only_decides(self) -> None:
        file = filled()
        file["questions"] = file["questions"] * 6
        self.refused(file, "questions: at most 5")
        file = filled()
        file["questions"][0] |= {"to": "owner", "about": "which field"}
        self.refused(file, "question 1: about is one of function, process, priority")
        file["questions"][0] |= {"to": "somebody"}
        self.refused(file, "question 1: to is one of requester, owner")
        file["questions"][0] |= {"to": "requester", "about": ""}
        self.assertEqual(self.run_command(file, "check")[0], 0)

    def test_a_new_function_needs_the_business_analysis(self) -> None:
        for change, reason in (
            (lambda f: f["business"].update(role=""), "business: role"),
            (lambda f: f["business"]["scale"].update(count="often"), "business: scale, count has no number"),
            (lambda f: f["business"]["scale"].update(read_from=""), "business: scale, read_from"),
            (lambda f: f["business"].update(examples=[]), "business: 1 real documents as examples"),
            (lambda f: f["card"].update(not_covered=[]), "business: card, not_covered says what this function leaves out"),
            (lambda f: f.pop("business"), "business: step"),
        ):
            with self.subTest(reason=reason):
                file = filled("feature")
                change(file)
                self.refused(file, reason)
        self.assertNotIn("business", filled("error"))

    def test_a_new_function_needs_two_options_and_the_native_way_shown(self) -> None:
        for change, reason in (
            (lambda f: f["system"].update(native_shown="it has price lists"), "system: native_shown"),
            (lambda f: f["system"]["options"].pop(), "system: 2-4 options"),
            (lambda f: f["system"]["options"][1].update(cons=""), "system: option 2, cons"),
            (lambda f: f["system"].update(chosen="the best one"), "system: chosen is the name of one option"),
            (lambda f: f["system"].update(chosen_by=""), "system: chosen_by"),
        ):
            with self.subTest(reason=reason):
                file = filled("feature")
                change(file)
                self.refused(file, reason)
        card = self.run_command(filled("feature"), "card")[1]
        self.assertIn("| price list (chosen) | native | one more read |", card)
        self.assertIn("Size: small.", card)

    def test_the_size_of_the_analysis_follows_what_changes(self) -> None:
        self.assertTrue(request_card.small(filled("feature")))
        self.assertFalse(request_card.small(larger()))
        self.assertEqual(self.run_command(larger(), "check")[0], 0)
        short = larger()
        short["business"]["rules"], short["business"]["examples"] = [], short["business"]["examples"][:1]
        short["system"] |= {"risks": [], "test_plan": "", "integration": {}}
        _, _, err, _ = self.run_command(short, "check")
        for reason in ("business: 3 real documents", "business: rules, at least one", "system: test_plan", "system: integration, data_owner",
                       "system: integration, on_refusal", "system: risks, at least one"):
            self.assertIn(reason, err)
        risky = filled("feature")
        risky["card"]["risk"] = "high"
        self.assertFalse(request_card.small(risky))
        self.assertIn("When the other system refuses: the label says that no price was found.", self.run_command(larger(), "card")[1])

    def test_a_new_function_passes_with_five_questions_of_a_builder(self) -> None:
        file = filled("feature")
        code, _, err, _ = self.run_command(file, "ready", "--by", "reader", "--verdict", "pass", "--note", "opened label 7")
        self.assertEqual(code, 1)
        self.assertIn("ready: a new function passes with 5 questions of a builder", err)
        code, _, err, _ = self.run_command(file, "ready", "--by", "reader", "--verdict", "pass", "--note", "opened label 7", "--q", "no answer")
        self.assertIn("ready: each --q is", err)
        options = [part for question in FIVE for part in ("--q", question)]
        code, _, _, saved = self.run_command(file, "ready", "--by", "reader", "--verdict", "pass", "--note", "opened label 7", *options)
        self.assertEqual((code, len(saved["ready"]["questions"])), (0, 5))
        self.assertEqual(self.run_command(filled("error"), "ready", "--by", "reader", "--verdict", "pass", "--note", "opened label 7")[0], 0)
        self.assertEqual(self.run_command(file, "ready", "--by", "reader", "--verdict", "fail", "--note", "the price field is not named")[0], 0)

    def test_step_says_where_the_request_stands(self) -> None:
        def stands(file: dict) -> str:
            return self.run_command(file, "step")[1]
        file = filled("feature")
        self.assertIn("f (ready to build), quality 5/5: a reader who did not write it", stands(file))
        file["system"]["options"] = []
        self.assertIn("e (system analysis)", stands(file))
        file["business"]["role"] = ""
        self.assertIn("d (business analysis), quality 5/5: business: role", stands(file))
        file["kind"] = "wish"
        self.assertIn("c (kind)", stands(file))
        file["questions"][0]["answer"] = ""
        self.assertIn("b (answer first, then questions)", stands(file))
        file["source"]["words"] = ""
        self.assertIn("a (words and quality)", stands(file))
        question = filled()
        question["kind"] = "question"
        self.assertIn("c (kind), quality 5/5: ends here without a card: answer it", stands(question))
        _, _, _, ready = self.run_command(filled(), "ready", "--by", "reader", "--verdict", "pass", "--note", "opened label 7")
        self.assertIn("g (done), quality 5/5: release, then the same points checked again", stands(ready))

    def test_an_empty_file_lists_everything_and_never_crashes(self) -> None:
        for file in ({}, *(request_card.blank(kind) for kind in request_card.LISTS["kinds"])):
            self.refused(file, "source: words")
        self.assertEqual(self.run_command([], "card")[0], 2)


if __name__ == "__main__":
    unittest.main()
