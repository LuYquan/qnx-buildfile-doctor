# Invalid buildfile: structure / semantics (S*) and syntax (P*).
# Each construct is expected to trigger the rule noted in its comment.

# S002: bootfile is not the first file specification
/bin/first = /bin/first
[virtual=x86_64,elf] .boot = {
    startup-bios
    PATH=/proc/boot procnto
}

# S003: second bootfile
[virtual=x86_64,elf] .boot2 = {
    startup-bios
    PATH=/proc/boot procnto
}

# S004: duplicate target
/bin/dup = /bin/dup
/bin/dup = /bin/dup

# S006: path through a symlink target
[type=link] /etc/link = /etc/real
/etc/link/file = /etc/file

# S007: type=link without target=host
[type=link] /bin/plainlink

# S008: type=dir with a host (host is ignored)
/type-dir-host = /some/host/dir
[type=dir] /type-dir-host2 = /some/host/dir

# S009: +optional on a bootstrap executable
[+optional] /proc/boot/startup-bios = /proc/boot/startup-bios

# S010: ZLIB image is not bootable
[compress=1] /bin/zlibapp = /bin/zlibapp

# S011: +raw on a shared object
[+raw] /lib/libfoo.so = /lib/libfoo.so

# P006: missing space before '#'
/bin/hash#not-a-comment = /bin/hash

# P007: unclosed attribute bracket
[uid=0 /bin/unclosed = /bin/unclosed

# P009: empty target / empty host
= /bin/no-target
/bin/no-host =

# P010: unclosed quote
"/bin/unclosed-quote = /bin/unclosed-quote

# P011: unclosed ${VAR}
/bin/var = ${QNX_TARGET/x86_64/bin/app

# P012: backslash in path
/bin\backslash = /bin/backslash

# S012: global [type=...] line (warning, applies to all following files)
# (placed here so its sticky effect does not change the entries above)
[type=dir]

# S013: virtual on a line by itself
[virtual=x86_64,elf]

# S014/S015: bootstrap inside the bootfile does not start with startup-*
# and does not end with procnto (see the .boot entries above: the first
# .boot starts with startup-bios and ends with procnto, so it is fine;
# the second .boot2 is the broken one, but it is also S003).
# A dedicated broken bootstrap is in invalid-bootstrap.buildfile.

# P008: unterminated inline file
/bin/unterminated = {
    some content here
