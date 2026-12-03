# Valid buildfile: bootable AArch64 raw image.
#
# Adapted from the QNX 8.0 mkifs documentation
# (https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html,
# "virtual attribute": the raw bootfile is only available for aarch64le).
# Expected result: no diagnostics.

[search=.:${QNX_TARGET}/aarch64le/lib]
[virtual=aarch64le,raw +compress] .boot = {
    startup-aarch64
    PATH=/proc/boot:/bin:/usr/bin LD_LIBRARY_PATH=/proc/boot:/lib:/usr/lib:/lib/dll procnto -vv
}

[+script] .script = {
    display_msg Booting on AArch64
    reopen /dev/console
    [+session] sh
}

[perms=0755] /bin/sh = /bin/sh
