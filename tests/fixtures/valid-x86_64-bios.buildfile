# Valid buildfile: bootable x86_64 BIOS image.
#
# Adapted from the QNX 8.0 mkifs documentation
# (https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html,
# "virtual attribute" and "Script files" sections) and the QNX 8.0
# "Building Embedded Systems" buildfile examples.
# Expected result: no diagnostics.

[search=.:${QNX_TARGET}/x86_64/lib:${QNX_TARGET}/x86_64/usr/lib]
[virtual=x86_64,bios +compress] .boot = {
    startup-bios
    PATH=/proc/boot:/bin:/usr/bin LD_LIBRARY_PATH=/proc/boot:/lib:/usr/lib:/lib/dll procnto -vv
}

[+script] .script = {
    display_msg Welcome to QNX Neutrino 8.0
    reopen /dev/console
    [+session] sh
}

[perms=0755] /bin/sh = /bin/sh
[perms=0755] /bin/ls = /bin/ls
