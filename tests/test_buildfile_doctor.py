"""Tests for qnx-buildfile-doctor.

Run with:  python3 -m unittest discover -s tests -v
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from buildfile_doctor.checks import check_host, check_structure  # noqa: E402
from buildfile_doctor.cli import check_file, main  # noqa: E402
from buildfile_doctor.parser import parse_buildfile  # noqa: E402
from buildfile_doctor.rules import RULES  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def rules_of(path: Path, **kwargs) -> list[str]:
    diags = check_file(path, **kwargs)
    return [d.rule for d in diags]


def errors_of(path: Path, **kwargs) -> list[str]:
    return [d.rule for d in check_file(path, **kwargs)
            if d.severity.value == "error"]


class TestValidFixtures(unittest.TestCase):
    def test_x86_64_bios_is_clean(self):
        self.assertEqual(check_file(FIXTURES / "valid-x86_64-bios.buildfile"),
                         [])

    def test_aarch64_raw_is_clean(self):
        self.assertEqual(check_file(FIXTURES / "valid-aarch64-raw.buildfile"),
                         [])

    def test_valid_attrs_is_clean(self):
        self.assertEqual(check_file(FIXTURES / "valid-attrs.buildfile"), [])

    def test_dupignore_warns_once(self):
        diags = check_file(FIXTURES / "valid-dupignore.buildfile")
        self.assertEqual([d.rule for d in diags], ["S005"])
        self.assertEqual(diags[0].severity.value, "warning")


class TestInvalidAttrs(unittest.TestCase):
    PATH = FIXTURES / "invalid-attrs.buildfile"

    def test_each_bad_attribute_is_flagged(self):
        found = set(rules_of(self.PATH))  # includes warnings (V017/V019/V025)
        expected = {
            "P001", "P002", "P003", "P004", "P005", "V001", "V002", "V003",
            "V004", "V005", "V006", "V007", "V008", "V009", "V010", "V011",
            "V012", "V013", "V014", "V015", "V016", "V017", "V018", "V019",
            "V020", "V021", "V022", "V023", "V024", "V025",
        }
        self.assertTrue(expected <= found,
                        f"missing rules: {sorted(expected - found)}")

    def test_no_false_rule_ids(self):
        for rule in rules_of(self.PATH):
            self.assertIn(rule, RULES)


class TestInvalidStructure(unittest.TestCase):
    PATH = FIXTURES / "invalid-structure.buildfile"

    def test_structure_rules_fire(self):
        found = set(rules_of(self.PATH))
        for rule in ("S002", "S003", "S004", "S006", "S007", "S008", "S009",
                     "S010", "S011", "S012", "S013",
                     "P006", "P007", "P008", "P009", "P010", "P011", "P012"):
            self.assertIn(rule, found, f"{rule} did not fire")

    def test_no_false_rule_ids(self):
        for rule in rules_of(self.PATH):
            self.assertIn(rule, RULES)


class TestBootstrapAndScript(unittest.TestCase):
    def test_bootstrap_order(self):
        found = set(rules_of(FIXTURES / "invalid-bootstrap.buildfile"))
        self.assertIn("S014", found)
        self.assertIn("S015", found)

    def test_script_rules(self):
        found = set(rules_of(FIXTURES / "invalid-script.buildfile"))
        for rule in ("S017", "S018", "S019", "S020"):
            self.assertIn(rule, found, f"{rule} did not fire")


class TestHostChecks(unittest.TestCase):
    def test_missing_host_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "real-app").write_text("x")
            diags = check_file(FIXTURES / "host-check.buildfile",
                               check_host_files=True, rootdir=tmp)
            by_rule = {}
            for d in diags:
                by_rule.setdefault(d.rule, []).append(d.message)
            self.assertEqual(by_rule.get("H001", []).__len__(), 1)
            self.assertIn("missing-app", by_rule["H001"][0])
            self.assertEqual(by_rule.get("H002", []).__len__(), 1)
            self.assertIn("QNX_TARGET", by_rule["H002"][0])

    def test_host_checks_off_by_default(self):
        found = set(rules_of(FIXTURES / "host-check.buildfile"))
        self.assertNotIn("H001", found)
        self.assertNotIn("H002", found)


class TestParserUnits(unittest.TestCase):
    def test_comment_needs_space(self):
        parsed = parse_buildfile("/bin/a = /bin/a#x\n", "t")
        self.assertIn("P006", [d.rule for d in parsed.diagnostics])

    def test_comment_with_space_is_fine(self):
        parsed = parse_buildfile("/bin/a = /bin/a # comment\n", "t")
        self.assertEqual(parsed.diagnostics, [])

    def test_hash_inside_inline_is_content(self):
        parsed = parse_buildfile(
            "[+script] .script = {\n  display_msg a # b\n}\n", "t")
        self.assertEqual(parsed.diagnostics, [])
        self.assertEqual(parsed.entries[0].inline_lines[0][1].strip(),
                         "display_msg a # b")

    def test_backslash_continuation(self):
        parsed = parse_buildfile("[uid=0 \\\n gid=0] /bin/a = /bin/a\n", "t")
        self.assertEqual(parsed.diagnostics, [])
        self.assertEqual(len(parsed.entries[0].attrs), 2)

    def test_conditional_attribute(self):
        parsed = parse_buildfile("[?+optional] /bin/a = /bin/a\n", "t")
        self.assertEqual(parsed.diagnostics, [])
        self.assertTrue(parsed.entries[0].attrs[0].conditional)

    def test_empty_buildfile(self):
        parsed = parse_buildfile("", "t")
        diags = check_structure(parsed)
        self.assertIn("S001", [d.rule for d in diags])

    def test_suggestion_for_typo(self):
        parsed = parse_buildfile("[permss=0755] /bin/a = /bin/a\n", "t")
        self.assertIn("perms", parsed.diagnostics[0].message)


class TestCli(unittest.TestCase):
    def test_exit_zero_on_valid(self):
        self.assertEqual(
            main([str(FIXTURES / "valid-x86_64-bios.buildfile")]), 0)

    def test_exit_one_on_errors(self):
        self.assertEqual(
            main([str(FIXTURES / "invalid-attrs.buildfile")]), 1)

    def test_strict_turns_warnings_into_exit_two(self):
        self.assertEqual(
            main(["--strict",
                  str(FIXTURES / "valid-dupignore.buildfile")]), 2)

    def test_warnings_only_exit_zero_without_strict(self):
        self.assertEqual(
            main([str(FIXTURES / "valid-dupignore.buildfile")]), 0)

    def test_json_output_parses(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "out.json")
            proc = subprocess.run(
                [sys.executable, "-m", "buildfile_doctor", "--format", "json",
                 str(FIXTURES / "invalid-attrs.buildfile")],
                capture_output=True, text=True, cwd=Path(__file__).parent.parent,
                env={**os.environ, "PYTHONPATH": "src"})
            data = json.loads(proc.stdout)
            self.assertIsInstance(data, list)
            self.assertTrue(data)
            self.assertIn("rule", data[0])
            self.assertEqual(proc.returncode, 1)

    def test_list_checks(self):
        self.assertEqual(main(["--list-checks"]), 0)

    def test_missing_file(self):
        diags = check_file(Path("/nonexistent/buildfile"))
        self.assertEqual(diags[0].rule, "IO")


if __name__ == "__main__":
    unittest.main()
