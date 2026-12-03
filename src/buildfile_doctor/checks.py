"""Structure/semantic checks (S rules) and host-filesystem checks (H rules).

These run on the parsed buildfile, after the parser's P/V rules have fired.
They need the whole file: entry order, duplicates, the bootstrap sequence
and the [+script] contents.
"""

from __future__ import annotations

import os
import re

from .diagnostics import Diagnostic, Severity
from .parser import FileEntry, ParsedFile
from .rules import (
    RULES,
    SCRIPT_INTERNAL_COMMANDS,
    SCRIPT_MODIFIERS_BOOL,
    SCRIPT_MODIFIERS_VALUE,
)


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


def _is_script_entry(entry: FileEntry) -> bool:
    return (entry.kind == "inline" and "script" in entry.effective
            and entry.effective["script"].sign == "+")


def _is_boot_entry(entry: FileEntry) -> bool:
    # Only the bootfile line itself carries virtual/physical; a bare
    # [virtual=...] line (S013) must not make every following file a
    # "bootfile" through sticky attributes.
    return any(a.name in ("virtual", "physical") for a in entry.attrs)


def check_structure(parsed: ParsedFile) -> list[Diagnostic]:
    """S-rule checks on a fully parsed buildfile."""
    diags: list[Diagnostic] = []
    filename = parsed.filename
    entries = [e for e in parsed.entries if e.kind != "attr-only"]

    if not entries:
        diags.append(_diag(filename, 1, 1, "S001",
                            "buildfile contains no file entries; mkifs has "
                            "nothing to put in the image",
                            "add at least one file specification, e.g. "
                            "proc/boot/procnto = procnto"))
        return diags

    # S002: bootfile must be the first file specification.
    boot_entries = [e for e in entries if _is_boot_entry(e)]
    if len(boot_entries) >= 1 and boot_entries[0] is not entries[0]:
        diags.append(_diag(
            filename, boot_entries[0].line, boot_entries[0].column, "S002",
            f"bootfile {boot_entries[0].target or boot_entries[0].host or ''!r} "
            f"is not the first file specification; the bootfile must be "
            f"the first file in the buildfile",
            "move the bootfile line (the one with virtual=...) to the top "
            "of the buildfile"))
    # S003: only one bootfile.
    if len(boot_entries) > 1:
        for extra in boot_entries[1:]:
            diags.append(_diag(
                filename, extra.line, extra.column, "S003",
                "multiple bootfiles: only one file may carry "
                "virtual=/physical=",
                "keep a single bootfile; use [+script] for further "
                "startup programs"))
    # S013: attribute-only virtual/physical line.
    for entry in parsed.entries:
        if entry.kind == "attr-only" and any(
                a.name in ("virtual", "physical") for a in entry.attrs):
            diags.append(_diag(
                filename, entry.line, entry.column, "S013",
                "virtual/physical on a line by itself; it must be attached "
                "to the bootfile specification",
                "put virtual=... in the [...] group of the bootfile line"))
    # S012: a global [type=...] line sets the default for every following
    # file (mkifs: "a type directive in a single attribute group that
    # appears alone on a line ... is global in scope").
    for entry in parsed.entries:
        if entry.kind == "attr-only" and "type" in entry.effective:
            diags.append(_diag(
                filename, entry.line, entry.column, "S012",
                f"global [type={entry.effective['type'].value}] applies to "
                f"all following files unless they override it",
                "scope it to one line, e.g. [type=dir] /tmp = /tmp, or "
                "add type=file to the files that must not be directories"))
            break

    # S004/S005: duplicate target paths.
    seen_targets: dict[str, FileEntry] = {}
    for entry in entries:
        if entry.target is None:
            continue
        first = seen_targets.get(entry.target)
        if first is None:
            seen_targets[entry.target] = entry
            continue
        dupignore = entry.effective.get("dupignore")
        if dupignore is not None and dupignore.sign == "+":
            diags.append(_diag(
                filename, entry.line, entry.column, "S005",
                f"duplicate target {entry.target!r}; with +dupignore the "
                f"second copy is dropped silently",
                "remove the duplicate entry, or the +dupignore attribute "
                "if both copies are needed"))
        else:
            diags.append(_diag(
                filename, entry.line, entry.column, "S004",
                f"duplicate target {entry.target!r} (first defined at "
                f"line {first.line}); a target may only appear once "
                f"unless +dupignore is set",
                "rename one target, or add +dupignore to one entry"))

    # S006: a link target used as a directory in another entry's target.
    link_targets = {e.target for e in entries
                    if e.effective.get("type") is not None
                    and e.effective["type"].value == "link"
                    and e.target}
    for entry in entries:
        if entry.target is None or entry.target in link_targets:
            continue
        parts = entry.target.strip("/").split("/")
        for i in range(1, len(parts)):
            prefix = "/" + "/".join(parts[:i])
            if prefix in link_targets:
                diags.append(_diag(
                    filename, entry.line, entry.column, "S006",
                    f"target {entry.target!r} goes through {prefix!r}, "
                    f"which is a symbolic link; a link cannot be used as "
                    f"part of another path",
                    "put the file directly under the link's real target "
                    "directory, or drop the link"))
                break

    # Per-entry checks.
    for entry in entries:
        if entry.kind == "assign" and entry.host is not None:
            _check_assign_entry(entry, filename, diags)
        if entry.kind == "path":
            type_attr = entry.effective.get("type")
            if type_attr is not None and type_attr.value == "link":
                diags.append(_diag(
                    filename, entry.line, entry.column, "S007",
                    "[type=link] requires the target=host form (the host "
                    "is the symlink's target string); a plain path has no "
                    "link target",
                    f"use {entry.target} = /path/the/link/points/to"))
        if entry.kind == "inline":
            _check_inline_entry(entry, filename, diags)
        if "compress" in entry.effective:
            compress = entry.effective["compress"]
            if compress.value == "1":
                diags.append(_diag(
                    filename, entry.line, entry.column, "S010",
                    "compress=1 (ZLIB) makes the resulting image "
                    "non-bootable; mkifs refuses to boot ZLIB images",
                    "use compress=3 (UCL8, default) or compress=2 (LZO) "
                    "for a bootable image"))
        if "raw" in entry.effective and entry.effective["raw"].sign == "+":
            target = (entry.target or "").lower()
            if target.endswith(".so") or "/lib/" in target:
                diags.append(_diag(
                    filename, entry.line, entry.column, "S011",
                    f"+raw on {entry.target!r}: the file is copied "
                    f"verbatim and cannot be shared between processes",
                    "drop +raw for shared objects, or keep it only if "
                    "each process must have its own copy"))
        if "optional" in entry.effective \
                and entry.effective["optional"].sign == "+":
            target = (entry.target or "").lower()
            if "startup" in target or "procnto" in target:
                diags.append(_diag(
                    filename, entry.line, entry.column, "S009",
                    f"+optional on {entry.target!r}: bootstrap "
                    f"executables must be present or the system cannot boot",
                    "remove +optional from startup/procnto entries"))

    # Bootstrap sequence (only when there is a bootfile).
    if boot_entries:
        _check_bootstrap(entries, filename, diags)

    # Startup script (only one script file is meaningful; check each one).
    for entry in entries:
        if _is_script_entry(entry):
            _check_script(entry, filename, diags)
    if boot_entries and parsed.bootable \
            and not any(_is_script_entry(e) for e in entries):
        diags.append(_diag(
            filename, boot_entries[0].line, boot_entries[0].column, "S016",
            "bootable image has no [+script] section; the system boots "
            "with no commands run",
            "add an inline script file, e.g. [+script] .script = {\n"
            "  display_msg Welcome to QNX\n  reopen /dev/console\n  ...\n}"))

    return diags


def _check_assign_entry(entry: FileEntry, filename: str,
                        diags: list[Diagnostic]) -> None:
    type_attr = entry.effective.get("type")
    type_value = type_attr.value if type_attr else None
    if type_value == "dir" and entry.host is not None:
        diags.append(_diag(
            filename, entry.line, entry.column, "S008",
            f"[type=dir] {entry.target!r} ignores its host "
            f"{entry.host!r}; the directory is created empty",
            "drop the host part if you want an empty directory, or drop "
            "type=dir to copy the host directory's contents"))


def _check_inline_entry(entry: FileEntry, filename: str,
                        diags: list[Diagnostic]) -> None:
    if not entry.inline_lines:
        diags.append(_diag(
            filename, entry.line, entry.column, "S021",
            f"inline file {entry.target!r} is empty",
            "add content between '{' and '}', or use a host file instead"))
    # An inline file used as a bootable file list entry is only the script
    # file; other inline files are fine.  Nothing else to check here.


def _check_bootstrap(entries: list[FileEntry], filename: str,
                     diags: list[Diagnostic]) -> None:
    """The bootstrap sequence must start with startup-* and end with
    procnto (mkifs 8.0 buildfile docs, "Bootstrap files" example).

    The sequence lives inside the bootfile's inline file: its first
    non-comment line starts the startup executable, its last line starts
    procnto.  A bootfile that is a host file cannot be inspected here.
    """
    boot = next((e for e in entries if _is_boot_entry(e)), None)
    if boot is None or boot.kind != "inline":
        return
    lines = [(ln, c.strip()) for ln, c in boot.inline_lines
             if c.strip() and not c.strip().startswith("#")]
    if not lines:
        return

    def program_tokens(text: str) -> list[str]:
        # Bootstrap lines look like: [VAR=value ...] program [args ...]
        return [t for t in text.split() if "=" not in t]

    first_tokens = program_tokens(lines[0][1])
    if not first_tokens or not first_tokens[0].startswith("startup-"):
        diags.append(_diag(
            filename, lines[0][0], 1, "S014",
            f"bootstrap must start with a startup-* executable "
            f"(found {first_tokens[0] if first_tokens else ''!r})",
            "start the bootfile with e.g. startup-bios, then procnto"))
    last_tokens = program_tokens(lines[-1][1])
    if "procnto" not in last_tokens:
        diags.append(_diag(
            filename, lines[-1][0], 1, "S015",
            f"bootstrap must end with procnto (last line starts "
            f"{last_tokens[0] if last_tokens else ''!r})",
            "add procnto as the last bootstrap line, e.g. "
            "PATH=/proc/boot:/bin:/usr/bin "
            "LD_LIBRARY_PATH=/proc/boot:/lib:/usr/lib:/lib/dll procnto -vv"))


def _check_script(entry: FileEntry, filename: str,
                  diags: list[Diagnostic]) -> None:
    """Validate [+script] contents.

    mkifs 8.0: a script may contain only display_msg, procmgr_symlink,
    reopen and waitfor commands, plus lines that start a program.  It does
    not support branching, loops, redirection, pipes, subshells or wildcard
    matching.  Program lines take [+modifiers]; the documented modifiers
    are argv0=, cpu=, critical, external, pri= and session.
    """
    for line_no, raw in entry.inline_lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        col = raw.index(line[0]) + 1 if line else 1
        # A line may carry script modifiers: [+mod] command args
        mods = []
        rest = line
        m = re.match(r"^\[\s*([^\]]*)\]\s*(.*)$", line)
        if m:
            mods = m.group(1).split()
            rest = m.group(2)
        for mod in mods:
            _check_script_modifier(mod, filename, line_no, col, diags)
        if not rest:
            diags.append(_diag(
                filename, line_no, col, "S017",
                "script line has modifiers but no command",
                "add a command after the modifiers, e.g. "
                "[+session] sh -c '... '"))
            continue
        # Unsupported shell constructs.
        for bad, what in (("&&", "&& (command chaining)"),
                          ("||", "|| (command chaining)"),
                          ("|", "pipes"),
                          (">", "output redirection"),
                          ("<", "input redirection"),
                          (";", "';' (command separator)"),
                          ("`", "command substitution"),
                          ("$(", "command substitution"),
                          ("for ", "loops"), ("while ", "loops"),
                          ("if ", "branching"), ("case ", "branching"),
                          ("&", "background jobs")):
            if bad in rest:
                diags.append(_diag(
                    filename, line_no, col, "S017",
                    f"startup scripts do not support {what}",
                    "run the shell command from a separate program, or "
                    "spell out the commands line by line"))
                break
        cmd = rest.split(None, 1)[0] if rest.split() else ""
        if cmd in SCRIPT_INTERNAL_COMMANDS:
            continue
        if cmd in ("procnto", "startup-bios", "startup-uefi",
                   "startup-x86_64", "startup-aarch64"):
            diags.append(_diag(
                filename, line_no, col, "S017",
                f"{cmd!r} belongs in the bootstrap, not in the startup "
                f"script",
                "move it to the bootfile's inline file"))
            continue
        if cmd in ("sh", "ksh", "bash", "ls", "echo", "cat", "cp", "mv",
                   "rm", "mkdir", "sleep", "sync", "mount", "umount",
                   "slay", "pidin", "on", "waitfor", "reopen",
                   "display_msg", "procmgr_symlink"):
            continue
        if any(ch in cmd for ch in "*?["):
            diags.append(_diag(
                filename, line_no, col, "S020",
                f"wildcard in script command {cmd!r}: the startup script "
                f"does not expand wildcards",
                "spell out the full path of the program to run"))
            continue
        # Anything else: assume it is a program path/name; mkifs resolves it
        # from PATH at boot time, so we only warn about bare relative names
        # that are unlikely to resolve.
        if not cmd.startswith(("/", ".")):
            # Bare program names are normal in scripts (PATH lookup), so
            # no diagnostic.
            pass


def _check_script_modifier(mod: str, filename: str, line_no: int,
                           column: int, diags: list[Diagnostic]) -> None:
    if mod.startswith("?"):
        mod = mod[1:]
    if "=" in mod:
        name, _, value = mod.partition("=")
    else:
        name, value = mod, None
    sign = ""
    if name[:1] in "+-":
        sign, name = name[0], name[1:]
    if name in SCRIPT_MODIFIERS_BOOL:
        if value is not None:
            diags.append(_diag(
                filename, line_no, column, "S018",
                f"script modifier {name!r} takes no value",
                f"write +{name} or -{name}"))
        return
    if name in SCRIPT_MODIFIERS_VALUE:
        if value is None:
            diags.append(_diag(
                filename, line_no, column, "S019",
                f"script modifier {name!r} needs a value",
                f"write {name}=<value>"))
            return
        if name == "cpu":
            if value not in ("aarch64le", "x86_64"):
                diags.append(_diag(
                    filename, line_no, column, "S019",
                    f"invalid cpu value {value!r} in script modifier: "
                    f"expected aarch64le or x86_64",
                    "use e.g. [+cpu=x86_64]"))
        elif name == "pri":
            if not value.isdigit() or not 1 <= int(value) <= 63:
                diags.append(_diag(
                    filename, line_no, column, "S019",
                    f"invalid pri value {value!r} in script modifier: "
                    f"expected a priority 1..63",
                    "use e.g. [+pri=10]"))
        return
    diags.append(_diag(
        filename, line_no, column, "S018",
        f"unknown script modifier {name!r}; mkifs 8.0 documents "
        f"argv0, cpu, critical, external, pri and session",
        "drop the modifier or check its spelling"))


# ---------------------------------------------------------------------------
# Host filesystem checks (only with --check-host)
# ---------------------------------------------------------------------------

def check_host(parsed: ParsedFile, rootdir: str | None = None,
               search: list[str] | None = None) -> list[Diagnostic]:
    """H-rule checks: do the host files a buildfile references exist?

    - assign-form hosts are looked up relative to ``rootdir`` (default:
      the buildfile's directory), then under each --search directory.
    - plain paths are resolved through prefix= and search= attributes;
      unresolved ${VAR} references are reported as H002, not errors.
    """
    diags: list[Diagnostic] = []
    filename = parsed.filename
    base = rootdir or os.path.dirname(os.path.abspath(filename))
    search_dirs = list(search or [])

    def resolve(host: str, entry: FileEntry) -> str | None:
        """Return the resolved host path, or None if it cannot be resolved
        (because of ${VAR}) or does not exist."""
        if "${" in host:
            diags.append(_diag(
                filename, entry.line, entry.column, "H002",
                f"host path {host!r} contains an unresolved ${{VAR}}; "
                f"existence was not checked",
                "run with --rootdir and the variable exported, e.g. "
                "QNX_TARGET=/opt/qnx800/target/qnx8"))
            return None
        candidates = [os.path.join(base, host)]
        candidates += [os.path.join(d, host) for d in search_dirs]
        for cand in candidates:
            if os.path.exists(cand):
                return cand
        return ""

    for entry in parsed.entries:
        if entry.kind == "assign" and entry.host:
            if "${" in entry.host:
                resolve(entry.host, entry)
                continue
            found = resolve(entry.host, entry)
            if found == "":
                diags.append(_diag(
                    filename, entry.line, entry.column, "H001",
                    f"host file not found: {entry.host!r} (looked in "
                    f"{base} and --search dirs)",
                    "fix the host path, or point --search at the directory "
                    "that contains it"))
        elif entry.kind == "path" and entry.target:
            prefix = entry.effective.get("prefix")
            if prefix and prefix.value:
                host = prefix.value.rstrip("/") + "/" + entry.target.lstrip("/")
            else:
                host = entry.target
            if "${" in host:
                resolve(host, entry)
                continue
            if not os.path.exists(os.path.join(base, host)) and not any(
                    os.path.exists(os.path.join(d, host)) for d in search_dirs):
                diags.append(_diag(
                    filename, entry.line, entry.column, "H001",
                    f"host file not found: {host!r} (looked in {base} "
                    f"and --search dirs)",
                    "fix the path, or add a prefix= / search= attribute "
                    "that points at the host directory"))
    return diags
