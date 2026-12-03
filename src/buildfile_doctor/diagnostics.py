"""Diagnostic data model for qnx-buildfile-doctor.

A diagnostic is one finding in one buildfile: a location, a severity, a
stable rule id, a human-readable message and a suggested fix.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class Diagnostic:
    """A single finding."""

    file: str
    line: int
    column: int
    severity: Severity
    rule: str
    message: str
    fix: str = ""
    ref: str = ""

    def sort_key(self):
        return (self.file, self.line, self.column, self.rule)

    def format_text(self) -> str:
        head = (
            f"{self.file}:{self.line}:{self.column}: "
            f"{self.severity.value} [{self.rule}]: {self.message}"
        )
        if self.fix:
            return head + f"\n    fix: {self.fix}"
        return head

    def to_json(self) -> dict:
        return {
            "file": self.file,
            "line": self.line,
            "column": self.column,
            "severity": self.severity.value,
            "rule": self.rule,
            "message": self.message,
            "fix": self.fix,
            "ref": self.ref,
        }


def render_json(diagnostics: list[Diagnostic]) -> str:
    """Render diagnostics as a JSON array (one object per diagnostic)."""
    return json.dumps([d.to_json() for d in diagnostics], indent=2)


def render_text(diagnostics: list[Diagnostic]) -> str:
    """Render diagnostics as file:line:col: severity [rule]: message lines."""
    return "\n".join(d.format_text() for d in diagnostics)
