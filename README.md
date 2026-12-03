# qnx-buildfile doctor

A static checker for [QNX](https://www.qnx.com/) `mkifs` buildfiles
(QNX 8.0). It catches misspelled attributes, invalid attribute values,
broken bootstrap sequences and other buildfile mistakes **before** you run
`mkifs` — no QNX installation needed, no target hardware, no emulator.

Built for the [QNX Global Hackathon 2025](https://qnx.devpost.com/)
(Developer Tooling & Host Tools category).

## Why

A typo in a buildfile is usually discovered only after `mkifs` fails, or
worse, after the image boots and something is missing. `mkifs` itself is
forgiving about some mistakes and cryptic about others. This tool reads the
buildfile the way the QNX 8.0 documentation describes it and reports each
problem with its location, a suggested fix and a link to the relevant
documentation.

## Install

Python 3.9+ with **zero dependencies** (standard library only).

```sh
git clone https://github.com/LuYquan/qnx-buildfile-doctor
cd qnx-buildfile-doctor
python3 -m venv .venv && source .venv/bin/activate   # recommended on Debian/Ubuntu (PEP 668)
pip install -e .
```

Or run it without installing:

```sh
PYTHONPATH=src python3 -m buildfile_doctor myimage.buildfile
```

## Usage

```sh
buildfile-doctor [options] BUILDFILE [BUILDFILE ...]
```

| Option | What it does |
| --- | --- |
| `--format text` (default) / `--format json` | Output format |
| `--strict` | Treat warnings as errors (exit code 2 when only warnings are present) |
| `--check-host` | Also check that referenced host files exist |
| `--rootdir DIR` | Directory host paths are resolved against (default: each buildfile's directory) |
| `--search DIR` | Extra host directory to search (repeatable) |
| `--list-checks` | Print the check catalog and exit |

Exit codes: `0` = no diagnostics, `1` = at least one error,
`2` = warnings only under `--strict`, `3` = usage / I/O error.

## Example

```sh
$ buildfile-doctor myimage.buildfile
myimage.buildfile:7:1: error [S014]: bootstrap must start with a startup-* executable (found 'procnto')
    fix: start the bootfile with e.g. startup-bios, then procnto
myimage.buildfile:8:1: error [S015]: bootstrap must end with procnto (last line starts 'startup-bios')
    fix: add procnto as the last bootstrap line, e.g. PATH=/proc/boot:/bin:/usr/bin LD_LIBRARY_PATH=/proc/boot:/lib:/usr/lib:/lib/dll procnto -vv
2 error(s), 0 warning(s) in 1 file(s)
```

```sh
$ buildfile-doctor --format json myimage.buildfile
[
  {
    "file": "myimage.buildfile",
    "line": 7,
    "column": 1,
    "severity": "error",
    "rule": "S014",
    "message": "bootstrap must start with a startup-* executable (found 'procnto')",
    "fix": "start the bootfile with e.g. startup-bios, then procnto",
    "ref": "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html"
  }
]
```

A valid buildfile prints `no issues found in 1 file(s)` and exits 0.

## Checks

Every check is grounded in the QNX 8.0 `mkifs` documentation
(`--list-checks` prints the same catalog):

| ID | Severity | Check |
| --- | --- | --- |
| P001 | error | Multiple attribute groups on one line; combine them into a single `[...]` group |
| P002 | error | Unknown attribute (with a "did you mean …?" suggestion) |
| P003 | error | Malformed attribute token (e.g. spaces around `=`, boolean without `+`/`-`, value attribute without a value) |
| P004 | error | Duplicate attribute in one attribute group |
| P005 | error | Conflicting boolean attribute (`+x` and `-x` in one group) |
| P006 | error | Missing space before `#` comment |
| P007 | error | Unclosed attribute bracket |
| P008 | error | Unterminated inline file, or content on the same line as a brace |
| P009 | error | Empty target or host in `target=host` |
| P010 | error | Unclosed quote in file specification |
| P011 | error | Unclosed `${variable}` |
| P012 | warning | Backslash in file path; use forward slashes |
| P013 | error | Stray closing brace with no inline file open |
| V001 | error | Invalid `perms`/`dperms` value (octal, `*`, or symbolic mode) |
| V002 | error | Invalid `uid`/`gid` value (number or `*`) |
| V003 | error | Invalid `type` value (`link`, `fifo`, `file`, `dir`) |
| V004 | error | Invalid `compress` algorithm (1 = ZLIB, 2 = LZO, 3 = UCL8) |
| V005 | error | Invalid `autoso` value (`none`, `list`, `add`) |
| V006 | error | Invalid `ifs_csa` value (`none`, `crc32c`) |
| V007 | error | Invalid `sha256` (64 hex digits) / `sha512` (128 hex digits) hash |
| V008 | error | Invalid `cksum` value |
| V009 | error | Invalid `mtime` value (`*` or `YYYY-MM-DD-HH:MM:SS` UTC) |
| V010 | error | Invalid `pagesizes` value |
| V011 | error | Invalid `phys_align` value |
| V012 | error | Invalid `image`/`ram` address-space specification |
| V013 | error | Invalid `chain` address |
| V014 | error | Invalid `virtual` bootfile or CPU type (`binary`, `bios`, `elf`, `kpi`, `multiboot`, `raw`, `srec`, `uefi`; `aarch64le`, `x86_64`) |
| V015 | error | `physical` attribute is not implemented in QNX 8.0; use `virtual` |
| V016 | error | `code`/`data` attribute removed in QNX 8.0 |
| V017 | warning | Unknown `module` name; only `contextid` is documented |
| V018 | error | Empty `search` path |
| V019 | warning | Empty segment in `search` path |
| V020 | error | Invalid `keepsection` list |
| V021 | error | Invalid `linker` specification |
| V022 | error | Invalid `drop` pattern |
| V023 | error | `mount` must be an absolute path |
| V024 | error | Empty `cd`/`filter` value |
| V025 | warning | Ambiguous bare `compress`; use `+compress` or `compress=<1\|2\|3>` |
| S001 | error | Buildfile contains no file entries |
| S002 | error | Bootfile must be the first file specification in the buildfile |
| S003 | error | Multiple bootfiles |
| S004 | error | Duplicate target path without `+dupignore` |
| S005 | warning | Duplicate target path resolved by `+dupignore`; one entry is dropped |
| S006 | error | Symbolic link used in another entry's target path |
| S007 | error | `[type=link]` requires the `target=host` form |
| S008 | warning | `[type=dir]` with `target=host` creates an empty directory |
| S009 | error | `+optional` cannot be enabled for bootstrap executables |
| S010 | warning | `compress=1` (ZLIB) produces a non-bootable image |
| S011 | warning | `+raw` on a shared object prevents it from being shared |
| S012 | warning | Global `[type=...]` applies to all following files |
| S013 | warning | `virtual`/`physical` on a line by itself; put it on the bootfile line |
| S014 | error | Bootstrap must start with a `startup-*` executable |
| S015 | error | Bootstrap must end with `procnto` |
| S016 | warning | Bootable image has no `[+script]` section |
| S017 | error | Unsupported construct in startup script (pipes, redirection, branching, loops, `&&`/`\|\|`, subshells, …) |
| S018 | error | Unknown script modifier |
| S019 | error | Invalid script modifier value (`cpu`, `pri`, `argv0`) |
| S020 | warning | Glob character in script command name |
| S021 | warning | Empty inline file |
| H001 | error | Host file not found (`--check-host` only) |
| H002 | warning | Host path contains an unresolved `${VAR}`; existence not checked (`--check-host` only) |

Notes on scope:

- **QNX 8.0 only.** Attribute lists and value domains follow the QNX 8.0
  `mkifs` documentation. In particular, `code`/`data` (present in 6.x/7.x)
  and `physical` are gone in 8.0, and the `raw` bootfile is AArch64-only.
- **Static only.** The tool never runs `mkifs` and never needs a QNX
  installation. Host-file existence checks are opt-in (`--check-host`)
  because buildfiles normally reference `${QNX_TARGET}` paths that do not
  exist on a development host.
- **Sticky attributes.** A `[...]` line on its own sets defaults for the
  files that follow it, as documented — including the global `[type=...]`
  case, which is flagged (S012) because it silently changes every later
  file.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

Fixtures live in `tests/fixtures/`:

- `valid-x86_64-bios.buildfile` — bootable x86_64 BIOS image (adapted from
  the QNX 8.0 `mkifs` documentation examples).
- `valid-aarch64-raw.buildfile` — bootable AArch64 raw image.
- `valid-attrs.buildfile` — one valid example of every documented
  attribute value form.
- `valid-dupignore.buildfile` — duplicate target resolved with `+dupignore`.
- `invalid-attrs.buildfile` — one bad value per attribute (P002–V025).
- `invalid-structure.buildfile` — ordering, duplicates, links, syntax (S*/P*).
- `invalid-bootstrap.buildfile` — bootstrap not starting with `startup-*`
  and not ending with `procnto`.
- `invalid-script.buildfile` — unsupported script constructs and modifiers.
- `host-check.buildfile` — used by the `--check-host` tests.

## References

- QNX 8.0 `mkifs` documentation:
  <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html>
- QNX 8.0 "Building Embedded Systems" (buildfile syntax):
  <https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/buildfile_syntax.html>
- QNX Global Hackathon 2025 rules: <https://qnx.devpost.com/rules>

## License

MIT. See [LICENSE](LICENSE).
