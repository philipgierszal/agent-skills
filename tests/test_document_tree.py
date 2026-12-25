from __future__ import annotations

import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "architecture-hygiene-audit" / "scripts" / "document_tree.py"
SPEC = importlib.util.spec_from_file_location("document_tree", SCRIPT)
assert SPEC and SPEC.loader
document_tree = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(document_tree)

STUDY = "# Which cache fits us?\n\n## Why\n\nIt is fast.\n\n## What was decided\n\nThe small one.\n\nSee [sources](sources.md).\n"


class DocumentTreeTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.write("README.md", "[Guide](docs/guide.md) and [research](docs/research/)\n")
        self.write("docs/guide.md", "# Guide\n")
        self.write("docs/research/README.md", "- [Which cache fits us?](which-cache-fits-us/README.md)\n")
        self.write("docs/research/which-cache-fits-us/README.md", STUDY)
        self.write("docs/research/which-cache-fits-us/sources.md", "# Sources\n")

    def write(self, path: str, text: str) -> None:
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_text(text, encoding="utf-8")

    def found(self) -> list[tuple[str, str]]:
        return [(item["class"], item["path"]) for item in document_tree.audit(self.repo, "README.md", "docs/research")]

    def test_one_tree_has_no_findings(self) -> None:
        self.assertEqual(self.found(), [])

    def test_a_document_without_a_parent_is_an_orphan(self) -> None:
        self.write("docs/lost.md", "# Lost, but links to the [guide](guide.md)\n")
        self.assertEqual(self.found(), [("orphan-document", "docs/lost.md")])

    def test_a_name_must_say_the_content(self) -> None:
        self.write("README.md", "[Guide](docs/guide.md) [research](docs/research/) [a](docs/abc-123.md)\n")
        self.write("docs/abc-123.md", "# Something\n")
        self.assertEqual(self.found(), [("unclear-name", "docs/abc-123.md")])

    def test_a_study_needs_each_part(self) -> None:
        for old in ("?", "## Why", "## What was decided"):
            self.write("docs/research/which-cache-fits-us/README.md", STUDY.replace(old, "" if old == "?" else "## Other"))
            self.assertEqual(self.found(), [("incomplete-study", "docs/research/which-cache-fits-us/README.md")], old)

    def test_a_study_needs_sources_and_a_place_in_the_index(self) -> None:
        self.write("docs/guide.md", "[old study](research/how-we-test/README.md)\n")
        self.write("docs/research/how-we-test/README.md", STUDY.replace("See [sources](sources.md).", ""))
        path = "docs/research/how-we-test/README.md"
        self.assertEqual(self.found(), [("incomplete-study", path), ("unlisted-study", path)])

    def test_a_missing_root_index_is_reported(self) -> None:
        (self.repo / "README.md").unlink()
        self.assertEqual(self.found(), [("orphan-document", "README.md")])


if __name__ == "__main__":
    unittest.main()
