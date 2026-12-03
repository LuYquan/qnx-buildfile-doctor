"""Check catalog and mkifs attribute knowledge (QNX 8.0).

Every rule cites the QNX 8.0 mkifs documentation:
https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html

Attribute lists and value domains below are taken from that page. Where a
rule covers behaviour documented on the Devpost rules page, the ref points
there instead.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MKIFS_80_DOC = (
    "https://www.qnx.com/developers/docs/8.0/"
    "com.qnx.doc.neutrino.utilities/topic/m/mkifs.html"
)
BUILDFILE_SYNTAX_DOC = (
    "https://www.qnx.com/developers/docs/7.1/"
    "com.qnx.doc.neutrino.building/topic/buildfiles/buildfile_syntax.html"
)
DEVPOST_RULES = "https://qnx.devpost.com/rules"


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str  # "error" | "warning"
    title: str
    ref: str


# ---------------------------------------------------------------------------
# Check catalog
# ---------------------------------------------------------------------------

RULES: dict[str, Rule] = {}


def _rule(rule_id: str, severity: str, title: str, ref: str = MKIFS_80_DOC) -> None:
    RULES[rule_id] = Rule(rule_id, severity, title, ref)


# Parse / syntax
_rule("P001", "error", "Multiple attribute groups on one line; combine them into a single [...] group")
_rule("P002", "error", "Unknown attribute")
_rule("P003", "error", "Malformed attribute token")
_rule("P004", "error", "Duplicate attribute in one attribute group")
_rule("P005", "error", "Conflicting boolean attribute (+x and -x in one group)")
_rule("P006", "error", "Missing space before '#' comment")
_rule("P007", "error", "Unclosed attribute bracket")
_rule("P008", "error", "Unterminated inline file, or content on the same line as a brace")
_rule("P009", "error", "Empty target or host in target=host")
_rule("P010", "error", "Unclosed quote in file specification")
_rule("P011", "error", "Unclosed ${variable}")
_rule("P012", "warning", "Backslash in file path; use forward slashes")
_rule("P013", "error", "Stray closing brace with no inline file open")

# Attribute values
_rule("V001", "error", "Invalid perms/dperms value")
_rule("V002", "error", "Invalid uid/gid value")
_rule("V003", "error", "Invalid type value")
_rule("V004", "error", "Invalid compress algorithm")
_rule("V005", "error", "Invalid autoso value")
_rule("V006", "error", "Invalid ifs_csa value")
_rule("V007", "error", "Invalid sha256/sha512 hash")
_rule("V008", "error", "Invalid cksum value")
_rule("V009", "error", "Invalid mtime value")
_rule("V010", "error", "Invalid pagesizes value")
_rule("V011", "error", "Invalid phys_align value")
_rule("V012", "error", "Invalid image/ram address-space specification")
_rule("V013", "error", "Invalid chain address")
_rule("V014", "error", "Invalid virtual bootfile or CPU type")
_rule("V015", "error", "physical attribute is not implemented in QNX 8.0; use virtual")
_rule("V016", "error", "code/data attribute removed in QNX 8.0")
_rule("V017", "warning", "Unknown module name; only 'contextid' is documented")
_rule("V018", "error", "Empty search path")
_rule("V019", "warning", "Empty segment in search path")
_rule("V020", "error", "Invalid keepsection list")
_rule("V021", "error", "Invalid linker specification")
_rule("V022", "error", "Invalid drop pattern")
_rule("V023", "error", "mount must be an absolute path")
_rule("V024", "error", "Empty cd/filter value")
_rule("V025", "warning", "Ambiguous bare 'compress'; use +compress or compress=<1|2|3>")

# Structure / semantics
_rule("S001", "error", "Buildfile contains no file entries")
_rule("S002", "error", "Bootfile must be the first file specification in the buildfile")
_rule("S003", "error", "Multiple bootfiles (virtual/physical specified more than once)")
_rule("S004", "error", "Duplicate target path without +dupignore")
_rule("S005", "warning", "Duplicate target path resolved by +dupignore; one entry is dropped")
_rule("S006", "error", "Symbolic link used in another entry's target path")
_rule("S007", "error", "[type=link] requires the target=host form")
_rule("S008", "warning", "[type=dir] with target=host creates an empty directory")
_rule("S009", "error", "+optional cannot be enabled for bootstrap executables")
_rule("S010", "warning", "compress=1 (ZLIB) produces a non-bootable image")
_rule("S011", "warning", "+raw on a shared object prevents it from being shared")
_rule("S012", "warning", "Global [type=...] applies to all following files")
_rule("S013", "warning", "virtual/physical on a line by itself; put it on the bootfile line")
_rule("S014", "error", "Bootstrap must start with a startup-* executable")
_rule("S015", "error", "Bootstrap must end with procnto")
_rule("S016", "warning", "Bootable image has no [+script] section")
_rule("S017", "error", "Unsupported construct in startup script")
_rule("S018", "error", "Unknown script modifier")
_rule("S019", "error", "Invalid script modifier value")
_rule("S020", "warning", "Glob character in script command name")
_rule("S021", "warning", "Empty inline file")

# Host filesystem (only with --check-host)
_rule("H001", "error", "Host file not found")
_rule("H002", "warning", "Host path contains an unresolved ${VAR}; existence not checked")


# ---------------------------------------------------------------------------
# mkifs 8.0 attribute knowledge
# ---------------------------------------------------------------------------

# name -> kind: "bool" (needs +|-), "value" (needs =value), "dual"
# (compress: boolean form +|-compress, value form compress=<n>, and the bare
# name appears in the official attribute list).
BOOLEAN_ATTRS = {
    "autolink", "big_pages", "bigendian", "dupignore", "followlink",
    "include", "keeplinked", "optional", "page_align", "raw", "script",
}
VALUE_ATTRS = {
    "autoso", "cd", "chain", "cksum", "dperms", "drop", "filter", "gid",
    "ifs_csa", "image", "keepsection", "linker", "module", "mount",
    "mtime", "pagesizes", "perms", "phys_align", "physical", "prefix",
    "ram", "search", "sha256", "sha512", "type", "uid", "virtual",
}
DUAL_ATTRS = {"compress"}

KNOWN_ATTRS = BOOLEAN_ATTRS | VALUE_ATTRS | DUAL_ATTRS

# Attributes valid in QNX 6.x/7.x mkifs but removed from the QNX 8.0 list.
REMOVED_ATTRS = {
    "code": "the code= attribute (XIP vs copy) was removed in QNX 8.0",
    "data": "the data= attribute (XIP vs copy) was removed in QNX 8.0",
}

# Common mistakes: name -> suggestion.
SUGGESTIONS = {
    "littleendian": "use -bigendian instead",
    "keep": "no 'keep' attribute in mkifs 8.0; did you mean keepsection=?",
    "align": "use phys_align= instead",
    "executable": "there is no such attribute; executables are detected by mkifs",
}

TYPE_VALUES = {"link", "fifo", "file", "dir"}

# Bootfiles documented for QNX 8.0 mkifs, with the CPU types each supports.
# https://www.qnx.com/developers/docs/8.0/.../mkifs.html ("virtual attribute")
BOOTFILES: dict[str, set[str]] = {
    "binary": {"aarch64le", "x86_64"},
    "bios": {"x86_64"},
    "elf": {"aarch64le", "x86_64"},
    "kpi": {"x86_64"},
    "multiboot": {"x86_64"},
    "raw": {"aarch64le"},
    "srec": {"aarch64le", "x86_64"},
    "uefi": {"x86_64"},
}
KNOWN_CPUS = {"aarch64le", "x86_64"}
DEFAULT_CPU = "x86_64"

COMPRESS_ALGORITHMS = {"1": "ZLIB", "2": "LZO", "3": "UCL8"}
AUTOSO_VALUES = {"n", "no", "non", "none", "l", "li", "lis", "list",
                 "a", "ad", "add"}
IFSCSA_VALUES = {"none", "crc32c"}

# Script-file modifiers (mkifs 8.0 "Script files" section).
SCRIPT_MODIFIERS_BOOL = {"critical", "external", "session"}
SCRIPT_MODIFIERS_VALUE = {"argv0", "cpu", "pri"}
SCRIPT_INTERNAL_COMMANDS = {"display_msg", "procmgr_symlink", "reopen", "waitfor"}

_SIZE_RE = re.compile(r"^(?:0[xX][0-9a-fA-F]+|\d+)(?:[kKmMgG])?$")
_HEX_RE = re.compile(r"^[0-9a-fA-F]+$")
_NUMBER_RE = re.compile(r"^(?:0[xX][0-9a-fA-F]+|\d+)$")


def is_size(value: str) -> bool:
    """A size: decimal or 0x hex integer with optional k/m/g suffix."""
    return bool(_SIZE_RE.match(value))


def is_number(value: str) -> bool:
    """A plain number: decimal or 0x hex integer, no suffix."""
    return bool(_NUMBER_RE.match(value))


_SYMBOLIC_PERM_RE = re.compile(
    r"^([ugoa]*[+=-][rwxsgt]+)(,([ugoa]*[+=-][rwxsgt]+))*$"
)


def is_perms_spec(value: str) -> bool:
    """perms/dperms value: number (chmod-style octal), '*', or symbolic mode.

    mkifs 8.0 "perms attribute": the spec may be a number just as with the
    chmod command, an asterisk, or a symbolic mode string
    [who] operator permissions[, ...].
    """
    if value == "*":
        return True
    if re.fullmatch(r"[0-7]{3,4}", value):
        return True
    return bool(_SYMBOLIC_PERM_RE.match(value))


def is_id_spec(value: str) -> bool:
    """uid/gid value: a number or '*' (mkifs 8.0 uid/gid attributes)."""
    return value == "*" or value.isdigit()


_MTIME_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})-(\d{2}):(\d{2}):(\d{2})$"
)


def is_mtime_spec(value: str) -> str | None:
    """mtime value: '*' or YYYY-MM-DD-HH:MM:SS (UTC). Returns an error string
    or None when valid."""
    if value == "*":
        return None
    m = _MTIME_RE.match(value)
    if not m:
        return "expected '*' or YYYY-MM-DD-HH:MM:SS"
    year, mon, day, hour, minute, sec = (int(g) for g in m.groups())
    if not 1 <= mon <= 12:
        return f"month {mon} out of range"
    if not 1 <= day <= 31:
        return f"day {day} out of range"
    if hour > 23:
        return f"hour {hour} out of range"
    if minute > 59:
        return f"minute {minute} out of range"
    if sec > 59:
        return f"second {sec} out of range"
    # Calendar validity (e.g. Feb 30).
    import datetime

    try:
        datetime.datetime(year, mon, day)
    except ValueError as exc:
        return str(exc)
    return None


def parse_addr_space(value: str) -> str | None:
    """Validate an image=/ram= address-space spec.

    Grammar (mkifs 8.0 "image"/"ram" attributes):
        [start_addr][-end_addr][,maxsize][=totalsize][%align]
    Returns an error string or None when valid.
    """
    if not value:
        return "empty address-space specification"
    rest = value
    # Optional start address.
    m = re.match(r"^(0[xX][0-9a-fA-F]+|\d+(?:[kKmMgG])?)", rest)
    if m:
        rest = rest[m.end():]
    if not rest:
        return None
    # Zero or more parameters, each with a distinct introducer.
    seen: set[str] = set()
    while rest:
        kind, rest = rest[0], rest[1:]
        if kind not in "-,=%":
            return f"unexpected character {kind!r} in address-space specification"
        if kind in seen:
            return f"duplicate {kind!r} parameter in address-space specification"
        seen.add(kind)
        m = re.match(r"^(0[xX][0-9a-fA-F]+|\d+(?:[kKmMgG])?)", rest)
        if not m:
            return f"missing value after {kind!r} in address-space specification"
        rest = rest[m.end():]
    return None
