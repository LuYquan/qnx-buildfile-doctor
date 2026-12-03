"""Command-line interface for qnx-buildfile-doctor.

Usage:
    python -m buildfile_doctor buildfile1 [buildfile2 ...]
    buildfile-doctor --format json --strict buildfile

Exit codes: 0 = no diagnostics, 1 = at least one error, 2 = warnings only
under --strict, 3 = usage/IO error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .checks import check_host, check_structure
from .diagnostics import Diagnostic, Severity, render_json, render_text
from .parser import parse_buildfile
from .rules import RULES


def check_file(path: Path, *, check_host_files: bool = False,
               rootdir: str | None = None,
               search: list[str] | None = None) -> list[Diagnostic]:
    """Run every check on one buildfile and return sorted diagnostics."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [Diagnostic(
            file=str(path), line=1, column=1,
            severity=Severity.ERROR, rule="IO",
            message=f"cannot read buildfile: {exc.strerror or exc}",
            fix="check the path and permissions",
            ref="")]
    parsed = parse_buildfile(text, str(path))
    diags = list(parsed.diagnostics)
    diags.extend(check_structure(parsed))
    if check_host_files:
        diags.extend(check_host(parsed, rootdir=rootdir, search=search))
    diags.sort(key=lambda d: d.sort_key())
    return diags


def _list_checks_text() -> str:
    lines = ["qnx-buildfile-doctor check catalog (QNX 8.0 mkifs):", ""]
    for rule_id in sorted(RULES):
        rule = RULES[rule_id]
        lines.append(f"  {rule_id}  [{rule.severity}]  {rule.title}")
    lines.append("")
    lines.append("References: https://www.qnx.com/developers/docs/8.0/"
                 "com.qnx.doc.neutrino.utilities/topic/m/mkifs.html")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="buildfile-doctor",
        description="Static checker for QNX mkifs buildfiles (QNX 8.0). "
                    "Finds misspelled attributes, invalid attribute values, "
                    "broken bootstrap sequences and other buildfile errors "
                    "before you run mkifs.",
    )
    parser.add_argument("buildfiles", nargs="*", metavar="BUILDFILE",
                        help="mkifs buildfile(s) to check")
    parser.add_argument("--version", action="version",
                        version=f"%(prog)s {__version__}")
    parser.add_argument("--format", choices=["text", "json"],
                        default="text",
                        help="output format (default: text)")
    parser.add_argument("--strict", action="store_true",
                        help="treat warnings as errors (exit code 2 when "
                             "only warnings are present)")
    parser.add_argument("--check-host", action="store_true",
                        help="also check that referenced host files exist "
                             "(paths are resolved relative to the buildfile's "
                             "directory unless --rootdir is given)")
    parser.add_argument("--rootdir", default=None,
                        help="directory host paths are resolved against "
                             "(default: each buildfile's directory)")
    parser.add_argument("--search", action="append", default=[],
                        metavar="DIR",
                        help="extra host directory to search for referenced "
                             "files (repeatable)")
    parser.add_argument("--list-checks", action="store_true",
                        help="print the check catalog and exit")
    args = parser.parse_args(argv)

    if args.list_checks:
        print(_list_checks_text())
        return 0
    if not args.buildfiles:
        parser.error("at least one BUILDFILE is required")

    all_diags: list[Diagnostic] = []
    for name in args.buildfiles:
        all_diags.extend(check_file(
            Path(name),
            check_host_files=args.check_host,
            rootdir=args.rootdir,
            search=args.search or None))

    if args.format == "json":
        print(render_json(all_diags))
    else:
        out = render_text(all_diags)
        if out:
            print(out)
        else:
            print(f"no issues found in {len(args.buildfiles)} file(s)")

    errors = sum(1 for d in all_diags if d.severity is Severity.ERROR)
    warnings = len(all_diags) - errors
    if args.format == "text":
        sys.stdout.flush()
        if all_diags:
            summary = (f"{errors} error(s), {warnings} warning(s) in "
                       f"{len(args.buildfiles)} file(s)")
            print(summary, file=sys.stderr)
    if errors:
        return 1
    if warnings and args.strict:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
