"""Parser for QNX mkifs buildfiles (QNX 8.0 grammar).

Grammar (mkifs 8.0 documentation, "Buildfiles" section):

    [attributes] file_specification

where the file specification is one of::

    path                    (plain path; resolved via prefix/search)
    target_path=host_path   (fetch host file/dir into the image)
    target_path={...}       (inline file; contents inside the buildfile)

Attributes are enclosed in one pair of square brackets, tokens separated by
blanks, no spaces around '='.  Boolean attributes take a '+'/'-' prefix,
value attributes take '=value', and a leading '?' makes a setting
conditional.  A '#' starts a comment, but only when preceded by a space.
Inside an inline file, '#' is not a comment and braces/backslashes must be
escaped.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

from .diagnostics import Diagnostic, Severity
from .rules import (
    BOOLEAN_ATTRS,
    DUAL_ATTRS,
    KNOWN_ATTRS,
    REMOVED_ATTRS,
    RULES,
    SUGGESTIONS,
    VALUE_ATTRS,
    is_id_spec,
    is_mtime_spec,
    is_perms_spec,
    is_size,
    parse_addr_space,
)
from .rules import (
    AUTOSO_VALUES,
    BOOTFILES,
    COMPRESS_ALGORITHMS,
    DEFAULT_CPU,
    IFSCSA_VALUES,
    KNOWN_CPUS,
    TYPE_VALUES,
)


@dataclass
class Attr:
    """One attribute token from a [...] group."""

    name: str
    value: str | None  # None for boolean attributes
    sign: str | None  # '+'/'-' for booleans, None otherwise
    conditional: bool
    raw: str
    line: int
    column: int  # 1-based column of the token within its line


@dataclass
class FileEntry:
    """One file specification (or attribute-only) line of a buildfile."""

    kind: str  # 'path' | 'assign' | 'inline' | 'attr-only'
    target: str | None  # target path in the image (None for attr-only)
    host: str | None  # host path for assign form, else None
    attrs: list[Attr] = field(default_factory=list)
    effective: dict[str, Attr] = field(default_factory=dict)
    inline_lines: list[tuple[int, str]] = field(default_factory=list)
    line: int = 0
    column: int = 0
    raw: str = ""


@dataclass
class ParsedFile:
    filename: str
    entries: list[FileEntry] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    bootable: bool = False  # a virtual/physical attribute is present


def _diag(filename: str, line: int, column: int, rule_id: str,
          message: str, fix: str = "") -> Diagnostic:
    rule = RULES[rule_id]
    return Diagnostic(
        file=filename,
        line=line,
        column=column,
        severity=Severity(rule.severity),
        rule=rule_id,
        message=message,
        fix=fix,
        ref=rule.ref,
    )


def _strip_comment(line: str) -> tuple[str, bool, int | None]:
    """Split a buildfile line into (code, had_comment, bad_hash_col).

    A '#' starts a comment only at the start of a line or when preceded by a
    space/tab, and never inside double quotes.  A '#' glued to the previous
    token is reported (column is 0-based) and kept as part of the code.
    """
    in_quote = False
    i = 0
    while i < len(line):
        ch = line[i]
        if in_quote:
            if ch == "\\" and i + 1 < len(line):
                i += 2
                continue
            if ch == '"':
                in_quote = False
            i += 1
            continue
        if ch == '"':
            in_quote = True
            i += 1
            continue
        if ch == "#":
            if i == 0 or line[i - 1] in " \t":
                return line[:i], True, None
            return line, False, i
        i += 1
    return line, False, None


def _count_trailing_backslashes(text: str) -> int:
    n = 0
    for ch in reversed(text):
        if ch == "\\":
            n += 1
        else:
            break
    return n


def _split_attr_tokens(content: str) -> tuple[list[tuple[str, int]], bool]:
    """Split bracket content into (token, 0-based column) pairs, honouring
    double quotes.  Returns (tokens, unclosed_quote)."""
    tokens: list[tuple[str, int]] = []
    cur: list[str] = []
    token_start: int | None = None
    in_quote = False
    i = 0
    while i < len(content):
        ch = content[i]
        if in_quote:
            cur.append(ch)
            if ch == "\\" and i + 1 < len(content):
                cur.append(content[i + 1])
                i += 2
                continue
            if ch == '"':
                in_quote = False
            i += 1
            continue
        if ch == '"':
            in_quote = True
            if token_start is None:
                token_start = i
            cur.append(ch)
            i += 1
            continue
        if ch in " \t":
            if cur:
                tokens.append(("".join(cur), token_start or 0))
                cur = []
                token_start = None
            i += 1
            continue
        if token_start is None:
            token_start = i
        cur.append(ch)
        i += 1
    if cur:
        tokens.append(("".join(cur), token_start or 0))
    return tokens, in_quote


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        return value[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return value


# ---------------------------------------------------------------------------
# Attribute value validation
# ---------------------------------------------------------------------------

def validate_attr_value(attr: Attr, filename: str) -> list[Diagnostic]:
    """Validate the value of one parsed attribute token."""
    diags: list[Diagnostic] = []
    name, value = attr.name, attr.value
    line, col = attr.line, attr.column

    def err(rule_id: str, message: str, fix: str = "") -> None:
        diags.append(_diag(filename, line, col, rule_id, message, fix))

    if name in ("perms", "dperms"):
        if value is not None and not is_perms_spec(value):
            err("V001",
                f"invalid {name} value {value!r}: expected an octal number "
                f"(e.g. 0755), '*', or a symbolic mode (e.g. u=rwx,go=rx)",
                f"use e.g. {name}=0755 or {name}=u=rwx,go=rx")
    elif name in ("uid", "gid"):
        if value is not None and not is_id_spec(value):
            err("V002",
                f"invalid {name} value {value!r}: expected a number or '*'",
                f"use e.g. {name}=0 or {name}=*")
    elif name == "type":
        if value is not None and value not in TYPE_VALUES:
            err("V003",
                f"invalid type value {value!r}: expected one of "
                f"{', '.join(sorted(TYPE_VALUES))}",
                "use type=file for a regular file, type=link for a symlink, "
                "type=dir for a directory, type=fifo for a named pipe")
    elif name == "compress":
        if value is not None and value not in COMPRESS_ALGORITHMS:
            err("V004",
                f"invalid compress algorithm {value!r}: expected 1 (ZLIB), "
                f"2 (LZO) or 3 (UCL8)",
                "use +compress for the default (UCL8), or compress=3")
    elif name == "autoso":
        if value is not None and value not in AUTOSO_VALUES:
            err("V005",
                f"invalid autoso value {value!r}: expected none, list or add "
                f"(prefixes n/l/a are accepted)",
                "use autoso=list to list missing libraries, autoso=add to add them")
    elif name == "ifs_csa":
        if value is not None and value not in IFSCSA_VALUES:
            err("V006",
                f"invalid ifs_csa value {value!r}: expected none or crc32c",
                "use ifs_csa=crc32c to inject an IFS checksums array")
    elif name in ("sha256", "sha512"):
        want = 64 if name == "sha256" else 128
        if value is not None and not re.fullmatch(r"[0-9a-fA-F]{%d}" % want, value):
            err("V007",
                f"invalid {name} value: expected {want} hexadecimal digits "
                f"without prefix or delimiters",
                f"provide the full {want}-digit hex digest of the host file")
    elif name == "cksum":
        if value is not None and not value.isdigit():
            err("V008",
                f"invalid cksum value {value!r}: expected the decimal number "
                f"produced by the cksum utility",
                "run cksum on the host file and use its number")
    elif name == "mtime":
        if value is not None:
            problem = is_mtime_spec(value)
            if problem:
                err("V009",
                    f"invalid mtime value {value!r}: {problem}",
                    "use mtime=* for the host timestamp, or "
                    "mtime=YYYY-MM-DD-HH:MM:SS (UTC)")
    elif name == "pagesizes":
        if value is not None:
            bad = [p for p in value.split(",") if not is_size(p.strip())]
            if bad or not value.strip():
                err("V010",
                    f"invalid pagesizes value {value!r}: expected a "
                    f"comma-separated list of sizes (e.g. 4k,64k)",
                    "use e.g. pagesizes=4k,64k")
    elif name == "phys_align":
        if value is not None:
            base = value[:-6] if value.endswith(",group") else value
            if not is_size(base):
                err("V011",
                    f"invalid phys_align value {value!r}: expected a size "
                    f"(e.g. 64k) optionally followed by ',group'",
                    "use e.g. phys_align=64k or phys_align=16M,group")
    elif name in ("image", "ram"):
        if value is not None:
            problem = parse_addr_space(value)
            if problem:
                err("V012",
                    f"invalid {name} value {value!r}: {problem}",
                    f"use e.g. {name}=0x1400000 or {name}=0x1000000,16M")
    elif name == "chain":
        if value is not None and not re.fullmatch(
                r"(?:0[xX][0-9a-fA-F]+|\d+)", value):
            err("V013",
                f"invalid chain value {value!r}: expected an address "
                f"(decimal or 0x hex)",
                "use e.g. chain=0x100000")
    elif name == "virtual":
        if value is not None:
            diags.extend(_validate_virtual(attr, filename))
    elif name == "physical":
        err("V015",
            "the physical attribute is not implemented in QNX 8.0; "
            "use virtual instead",
            "replace physical=... with virtual=... (same syntax)")
    elif name == "module":
        if value is not None and not value:
            err("V017", "empty module name",
                "use e.g. module=contextid (AArch64 only)")
        elif value is not None and value != "contextid":
            diags.append(_diag(
                filename, line, col, "V017",
                f"unknown module {value!r}; only 'contextid' is documented "
                f"for QNX 8.0 mkifs",
                "drop the attribute or check the module name against the "
                "QNX 8.0 documentation"))
    elif name == "search":
        if value is not None:
            if value == "":
                err("V018", "empty search path",
                    "list at least one directory, e.g. search=.:${MKIFS_PATH}")
            elif "" in value.split(":"):
                diags.append(_diag(
                    filename, line, col, "V019",
                    f"empty segment in search path {value!r} (leading, "
                    f"trailing or doubled ':')",
                    "remove the empty segment from the ':'-separated list"))
    elif name == "keepsection":
        if value is not None:
            parts = value.split(",")
            if any(not p.strip() for p in parts) or not value.strip():
                err("V020",
                    f"invalid keepsection value {value!r}: expected a "
                    f"comma-separated list of section names",
                    "use e.g. keepsection=.debug_info,.comment")
            else:
                bad = [p for p in parts
                       if not re.fullmatch(r"[A-Za-z0-9_.\-]+", p.strip())]
                if bad:
                    err("V020",
                        f"invalid section name(s) {bad} in keepsection",
                        "section names look like .text, QNX_info, "
                        ".note.gnu.build-id")
    elif name == "linker":
        if value is not None:
            problem = _validate_linker(value)
            if problem:
                err("V021", f"invalid linker value: {problem}",
                    "use e.g. linker=\"ldqnx.so -o %o %i\" or "
                    "linker=(3;2;1)ldqnx.so -o %o %i")
    elif name == "drop":
        if value is not None and value != "":
            for pat in value.split("|"):
                if not pat:
                    err("V022",
                        f"invalid drop pattern {value!r}: empty pattern "
                        f"between '|' separators",
                        "remove the empty pattern")
                    break
                if pat.endswith("\\"):
                    err("V022",
                        f"invalid drop pattern {pat!r}: trailing backslash "
                        f"escapes nothing",
                        "remove the trailing backslash")
                    break
    elif name == "mount":
        if value is not None and not value.startswith("/"):
            err("V023",
                f"invalid mount value {value!r}: expected an absolute path",
                "use e.g. mount=/ or mount=/ifs")
    elif name in ("cd", "filter"):
        if value is not None and value == "":
            err("V024", f"empty {name} value",
                f"give {name} a value or drop the attribute")
    return diags


def _validate_virtual(attr: Attr, filename: str) -> list[Diagnostic]:
    """Validate a virtual=[cpu,]bootfile [filter_args] value."""
    diags: list[Diagnostic] = []
    value = _unquote(attr.value or "")
    line, col = attr.line, attr.column

    def err(message: str, fix: str = "") -> None:
        diags.append(_diag(filename, line, col, "V014", message, fix))

    if not value.strip():
        err("empty virtual value",
            "use e.g. virtual=x86_64,elf or virtual=aarch64le,raw")
        return diags
    first = value.split(None, 1)[0]
    if "," in first or "/" in first:
        cpu, _, bootfile = first.replace("/", ",").partition(",")
        cpu = cpu.strip()
        bootfile = bootfile.strip()
    else:
        cpu, bootfile = DEFAULT_CPU, first
    if cpu not in KNOWN_CPUS:
        err(f"unknown CPU type {cpu!r} in virtual: QNX 8.0 documents "
            f"aarch64le and x86_64",
            "use virtual=aarch64le,... or virtual=x86_64,...")
        return diags
    if bootfile not in BOOTFILES:
        err(f"unknown bootfile {bootfile!r} in virtual: QNX 8.0 documents "
            f"{', '.join(sorted(BOOTFILES))}",
            "use e.g. virtual=x86_64,elf or virtual=aarch64le,raw")
        return diags
    if cpu not in BOOTFILES[bootfile]:
        err(f"bootfile {bootfile!r} is not available for CPU {cpu} "
            f"(supports {', '.join(sorted(BOOTFILES[bootfile]))})",
            f"use virtual={sorted(BOOTFILES[bootfile])[0]},{bootfile} or "
            f"pick another bootfile")
    return diags


def _validate_linker(value: str) -> str | None:
    """Validate a linker=[(em;et;pt)]spec value. Returns error or None."""
    rest = value
    if rest.startswith("("):
        m = re.match(r"^\(([^)]*)\)(.*)$", rest, re.S)
        if not m:
            return "unbalanced parentheses in linker id specification"
        ids, rest = m.group(1), m.group(2)
        parts = ids.split(";")
        if len(parts) != 3:
            return ("linker id specification must have three "
                    "';'-separated number lists (machine;type;segment)")
        for part in parts:
            if part.strip() == "":
                continue
            if not re.fullmatch(r"\d+(,\d+)*", part.strip()):
                return (f"bad number list {part!r} in linker id "
                        f"specification")
    if not rest.strip():
        return "missing linker specification"
    return None


# ---------------------------------------------------------------------------
# Attribute group parsing
# ---------------------------------------------------------------------------

def _parse_attr_group(content: str, group_col: int, line_no: int,
                      filename: str,
                      diags: list[Diagnostic]) -> list[Attr]:
    """Parse the inside of one [...] group. ``group_col`` is the 0-based
    column of '[' in the line."""
    attrs: list[Attr] = []
    tokens, unclosed_quote = _split_attr_tokens(content)
    if unclosed_quote:
        diags.append(_diag(filename, line_no, group_col + 1, "P010",
                            "unclosed quote in attribute group",
                            "close the double quote"))
    seen: dict[str, Attr] = {}
    for raw_tok, tok_off in tokens:
        col = group_col + 1 + tok_off + 1  # 1-based column of the token
        tok = raw_tok
        conditional = False
        if tok.startswith("?"):
            conditional = True
            tok = tok[1:]
        if tok == "" or tok == "=":
            diags.append(_diag(
                filename, line_no, col, "P003",
                "malformed attribute token: spaces around '=' are not "
                "allowed in attributes",
                "write e.g. [uid=0 gid=0] with no spaces around '='"))
            continue
        # Split name / value.  A leading '+'/'-' applies to the attribute
        # as a whole, so strip it before splitting on '='.
        if tok[:1] in "+-":
            sign, tok = tok[0], tok[1:]
        else:
            sign = None
        if "=" in tok:
            name, _, value = tok.partition("=")
            value = _unquote(value)
        else:
            name, value = tok, None
        if not name:
            diags.append(_diag(filename, line_no, col, "P003",
                                f"malformed attribute token {raw_tok!r}",
                                "each token must look like +name, -name or "
                                "name=value"))
            continue
        attr = Attr(name=name, value=value, sign=sign,
                    conditional=conditional, raw=raw_tok,
                    line=line_no, column=col)
        if name in seen:
            prev = seen[name]
            if prev.sign is not None and sign is not None \
                    and prev.sign != sign:
                diags.append(_diag(
                    filename, line_no, col, "P005",
                    f"conflicting boolean attribute: both {prev.sign}{name} "
                    f"and {sign}{name} in one group",
                    f"keep only one of {prev.sign}{name} / {sign}{name}"))
            else:
                diags.append(_diag(
                    filename, line_no, col, "P004",
                    f"duplicate attribute {name!r} in one attribute group",
                    f"keep a single {name} setting"))
            continue
        seen[name] = attr
        attrs.append(attr)
        diags.extend(_check_attr_form(attr, filename))
    return attrs


def _check_attr_form(attr: Attr, filename: str) -> list[Diagnostic]:
    """Form checks for one attribute token: known name, boolean/value shape."""
    diags: list[Diagnostic] = []
    name = attr.name
    line, col = attr.line, attr.column

    if name in REMOVED_ATTRS:
        diags.append(_diag(
            filename, line, col, "V016",
            f"{REMOVED_ATTRS[name]}; mkifs 8.0 does not recognise it",
            "remove the attribute; QNX 8.0 handles code/data placement "
            "without it"))
        return diags
    if name not in KNOWN_ATTRS:
        suggestion = ""
        lowered = name.lower()
        if lowered in KNOWN_ATTRS:
            suggestion = f"did you mean '{lowered}'?"
        elif name in SUGGESTIONS:
            suggestion = SUGGESTIONS[name]
        else:
            close = difflib.get_close_matches(name, sorted(KNOWN_ATTRS), n=1)
            if close:
                suggestion = f"did you mean '{close[0]}'?"
        diags.append(_diag(
            filename, line, col, "P002",
            f"unknown attribute {name!r}"
            + (f" ({suggestion})" if suggestion else ""),
            "check the spelling against the mkifs 8.0 attribute list"))
        return diags
    if name in BOOLEAN_ATTRS:
        if attr.sign is None:
            diags.append(_diag(
                filename, line, col, "P003",
                f"boolean attribute {name!r} needs a '+' or '-' prefix",
                f"write +{name} to enable or -{name} to disable it"))
        if attr.value is not None:
            diags.append(_diag(
                filename, line, col, "P003",
                f"boolean attribute {name!r} does not take a value",
                f"write +{name} or -{name}"))
    elif name in DUAL_ATTRS:  # compress
        if attr.value is None and attr.sign is None:
            diags.append(_diag(
                filename, line, col, "V025",
                "bare 'compress' is ambiguous",
                "use +compress (default UCL8) or compress=<1|2|3>"))
    else:  # value attribute
        if attr.sign is not None:
            diags.append(_diag(
                filename, line, col, "P003",
                f"value attribute {name!r} does not take a '+' or '-' prefix",
                f"write {name}=<value>"))
        if attr.value is None:
            diags.append(_diag(
                filename, line, col, "P003",
                f"value attribute {name!r} needs a value",
                f"write {name}=<value>"))
    if attr.name in VALUE_ATTRS or attr.name in DUAL_ATTRS:
        diags.extend(validate_attr_value(attr, filename))
    return diags


# ---------------------------------------------------------------------------
# Buildfile parsing
# ---------------------------------------------------------------------------

def _find_closing_bracket(text: str, start: int) -> int:
    """Index of the ']' closing the group opened at start, or -1.  Handles
    backslash-escaped ']' and double quotes."""
    in_quote = False
    i = start + 1
    while i < len(text):
        ch = text[i]
        if in_quote:
            if ch == "\\" and i + 1 < len(text):
                i += 2
                continue
            if ch == '"':
                in_quote = False
            i += 1
            continue
        if ch == '"':
            in_quote = True
            i += 1
            continue
        if ch == "\\" and i + 1 < len(text) and text[i + 1] == "]":
            i += 2
            continue
        if ch == "]":
            return i
        i += 1
    return -1


def _split_target_host(spec: str) -> tuple[str, str | None, int]:
    """Split a file specification on the first '=' outside quotes.

    Returns (target, host_or_None, eq_index).  host is None for plain paths.
    """
    in_quote = False
    i = 0
    while i < len(spec):
        ch = spec[i]
        if in_quote:
            if ch == "\\" and i + 1 < len(spec):
                i += 2
                continue
            if ch == '"':
                in_quote = False
            i += 1
            continue
        if ch == '"':
            in_quote = True
            i += 1
            continue
        if ch == "=":
            return spec[:i].strip(), spec[i + 1:].strip(), i
        i += 1
    return spec.strip(), None, -1


def parse_buildfile(text: str, filename: str) -> ParsedFile:
    """Parse one buildfile's text into entries plus parse diagnostics."""
    result = ParsedFile(filename=filename)
    diags = result.diagnostics
    entries = result.entries

    physical_lines = text.split("\n")
    n = len(physical_lines)
    sticky: dict[str, Attr] = {}
    in_inline = False
    inline_entry: FileEntry | None = None
    # Code of non-inline lines, for the ${...} scan at the end.
    code_lines: list[tuple[int, str]] = []

    i = 0
    while i < n:
        line_no = i + 1
        raw_line = physical_lines[i].rstrip("\r")
        if in_inline:
            # Inside an inline file the content is literal: '#' is not a
            # comment and a trailing backslash is just content.
            code = raw_line
            i += 1
        else:
            code, _, bad_hash = _strip_comment(raw_line)
            if bad_hash is not None:
                diags.append(_diag(filename, line_no, bad_hash + 1, "P006",
                                    "missing space before '#' comment; the "
                                    "'#' is part of the preceding token",
                                    "put a space before '#'"))
            # Join backslash-newline continuations (mkifs 8.0 allows a
            # backslash to escape a newline).
            buf = code
            while _count_trailing_backslashes(buf.rstrip()) % 2 == 1 \
                    and i + 1 < n:
                buf = buf.rstrip()[:-1]
                i += 1
                nxt, _, bad_hash2 = _strip_comment(
                    physical_lines[i].rstrip("\r"))
                if bad_hash2 is not None:
                    diags.append(_diag(filename, i + 1, bad_hash2 + 1,
                                        "P006",
                                        "missing space before '#' comment; "
                                        "the '#' is part of the preceding "
                                        "token",
                                        "put a space before '#'"))
                buf += nxt
            code = buf
            i += 1
            code_lines.append((line_no, code))

        stripped = code.strip()
        if in_inline:
            if stripped == "}" or stripped.startswith("} #") \
                    or stripped.startswith("}\t#"):
                in_inline = False
                inline_entry = None
                continue
            if stripped.startswith("}"):
                diags.append(_diag(
                    filename, line_no, code.index("}") + 1, "P008",
                    "content on the same line as the closing brace of an "
                    "inline file",
                    "put the closing '}' on a line by itself"))
                in_inline = False
                inline_entry = None
                continue
            assert inline_entry is not None
            inline_entry.inline_lines.append((line_no, code))
            continue

        if not stripped:
            continue
        if stripped == "}":
            diags.append(_diag(filename, line_no, code.index("}") + 1,
                                "P013",
                                "stray closing brace with no inline file open",
                                "remove the '}' or close the inline file "
                                "it belongs to"))
            continue

        # --- attribute groups ---
        attrs: list[Attr] = []
        rest = code.lstrip()
        rest_col = len(code) - len(rest)  # 0-based column of rest
        group_count = 0
        while rest.startswith("["):
            close = _find_closing_bracket(rest, 0)
            if close < 0:
                diags.append(_diag(
                    filename, line_no, rest_col + 1, "P007",
                    "unclosed attribute bracket '['",
                    "close the bracket: [...]"))
                rest = ""
                break
            group_count += 1
            if group_count > 1:
                diags.append(_diag(
                    filename, line_no, rest_col + 1, "P001",
                    "multiple attribute groups on one line; mkifs requires "
                    "all attributes in a single [...] group",
                    "merge them, e.g. [uid=0 gid=0] instead of "
                    "[uid=0] [gid=0]"))
            content = rest[1:close]
            attrs.extend(_parse_attr_group(content, rest_col, line_no,
                                           filename, diags))
            rest = rest[close + 1:].lstrip()
            rest_col = len(code) - len(rest) if rest else len(code)
        file_col = rest_col + 1  # 1-based column of the file specification

        if not rest:
            # Attribute-only line: sets sticky attributes for later files.
            entry = FileEntry(kind="attr-only", target=None, host=None,
                              attrs=attrs, line=line_no, column=file_col,
                              raw=code)
            entry.effective = dict(sticky)
            for a in attrs:
                entry.effective[a.name] = a
            entries.append(entry)
            for a in attrs:
                sticky[a.name] = a
            if any(a.name in ("virtual", "physical") for a in attrs):
                result.bootable = True
            continue

        # --- file specification ---
        if "\\" in rest and not rest.startswith('"'):
            # Backslashes in paths: allowed only as escapes; docs recommend
            # forward slashes.  A lone backslash before a normal character
            # is almost certainly a Windows-style path.
            diags.append(_diag(
                filename, line_no, file_col, "P012",
                "backslash in file path; use forward slashes (/) as "
                "directory separators",
                "rewrite the path with '/' separators"))
        target, host, eq = _split_target_host(rest)
        if eq >= 0:
            if not target:
                diags.append(_diag(filename, line_no, file_col, "P009",
                                    "empty target path in target=host",
                                    "give the target path in the image, "
                                    "e.g. /proc/boot/app = app"))
                continue
            if host is None or host == "":
                diags.append(_diag(filename, line_no, file_col, "P009",
                                    "empty host path in target=host",
                                    "give the host file to fetch, or drop "
                                    "the '=' for a plain path"))
                continue
            if host.startswith("{"):
                after = host[1:].strip()
                if after and not after.startswith("#"):
                    diags.append(_diag(
                        filename, line_no, file_col, "P008",
                        "inline file contents cannot be on the same line as "
                        "the opening brace",
                        "put '{' at the end of the line and the contents on "
                        "the following lines"))
                entry = FileEntry(kind="inline", target=_unquote(target),
                                  host=None, attrs=attrs, line=line_no,
                                  column=file_col, raw=code)
                entries.append(entry)
                in_inline = True
                inline_entry = entry
            else:
                entry = FileEntry(kind="assign", target=_unquote(target),
                                  host=_unquote(host), attrs=attrs,
                                  line=line_no, column=file_col, raw=code)
                entries.append(entry)
        else:
            if target.startswith('"') and not target.endswith('"'):
                diags.append(_diag(filename, line_no, file_col, "P010",
                                    "unclosed quote in file specification",
                                    "close the double quote"))
            entry = FileEntry(kind="path", target=_unquote(target), host=None,
                              attrs=attrs, line=line_no, column=file_col,
                              raw=code)
            entries.append(entry)

        # Effective attributes for this entry: sticky, overridden by its own.
        entry.effective = dict(sticky)
        for a in attrs:
            entry.effective[a.name] = a
        if any(a.name in ("virtual", "physical")
               for a in entry.effective.values()):
            result.bootable = True
        if entry.kind == "inline":
            # The inline entry was appended before effective was computed;
            # it is the same object, so the assignment above applies.
            pass

    if in_inline and inline_entry is not None:
        diags.append(_diag(
            filename, inline_entry.line, inline_entry.column, "P008",
            f"unterminated inline file starting at line "
            f"{inline_entry.line}: missing closing '}}'",
            "close the inline file with a '}' on a line by itself"))

    # Unclosed ${...} variables in non-inline lines.  Inside inline files
    # the content is literal, so ${...} there is target content, not a
    # variable reference.
    for line_no, code in code_lines:
        for m in re.finditer(r"\$\{[^}\n]*$", code):
            diags.append(_diag(filename, line_no, m.start() + 1, "P011",
                                f"unclosed variable {m.group(0)!r}",
                                "close it with '}', e.g. ${QNX_TARGET}"))

    result.diagnostics.sort(key=lambda d: d.sort_key())
    return result
