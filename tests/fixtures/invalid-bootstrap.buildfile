# Invalid buildfile: broken bootstrap sequence (S014/S015).
#
# The bootfile's inline file must start with a startup-* executable and
# end with procnto (QNX 8.0 mkifs docs, "Bootstrap files" example).

[virtual=x86_64,bios +compress] .boot = {
    PATH=/proc/boot procnto -vv
    startup-bios
}

[+script] .script = {
    display_msg Broken bootstrap
    reopen /dev/console
}
