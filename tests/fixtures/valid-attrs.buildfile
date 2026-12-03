# Valid buildfile: non-bootable file list with sticky attributes,
# links, directories, fifos and duplicate handling.
#
# Exercises the mkifs 8.0 attribute forms documented at
# https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html
# Expected result: no diagnostics.

[perms=0644 uid=0 gid=0]

/etc/hostname = {
    qnx-target
}

/etc = /etc
[type=dir] /tmp
[type=fifo] /var/run/pipe
[type=link] /bin/shlink = /bin/sh

[+dupignore] /etc/motd = /etc/motd

[compress=3] /usr/lib/libm.so = /usr/lib/libm.so
[autoso=list] /bin/app = /bin/app
[ifs_csa=crc32c] /proc/boot/procnto = /proc/boot/procnto
[sha256=0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef] /bin/app2 = /bin/app2
[mtime=*] /bin/app3 = /bin/app3
[mtime=2026-12-03-09:00:00] /bin/app4 = /bin/app4
[cksum=123456789] /bin/app5 = /bin/app5
[pagesizes=4k,64k] /bin/app6 = /bin/app6
[phys_align=64k] /bin/app7 = /bin/app7
[image=0x1400000,16M] /bin/app8 = /bin/app8
[chain=0x100000] /bin/app9 = /bin/app9
[keepsection=.debug_info,.comment] /bin/app10 = /bin/app10
[module=contextid] /bin/app11 = /bin/app11
[cd=/tmp] /bin/app12 = /bin/app12
[mount=/ifs] /bin/app13 = /bin/app13
[search=/lib:/usr/lib] /bin/app14 = /bin/app14
[linker="ldqnx.so -o %o %i"] /bin/app15 = /bin/app15
[drop=*.debug|*.map] /bin/app16 = /bin/app16
[perms=u=rwx,go=rx] /bin/app17 = /bin/app17
[perms=*] /bin/app18 = /bin/app18
