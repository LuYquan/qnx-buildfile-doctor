# Invalid buildfile: startup script errors (S017/S018/S019/S020).
#
# mkifs 8.0: a [+script] file may only contain display_msg,
# procmgr_symlink, reopen and waitfor commands, plus lines that start a
# program.  It does not support branching, loops, redirection, pipes,
# subshells or wildcard matching.  Documented modifiers are argv0, cpu,
# critical, external, pri and session.

[virtual=x86_64,bios +compress] .boot = {
    startup-bios
    PATH=/proc/boot procnto -vv
}

[+script] .script = {
    display_msg Script with problems
    sh -c "echo hi" | grep hi
    ls > /tmp/list
    if [ -f /bin/sh ]; then echo yes; fi
    for f in /bin/*; do echo $f; done
    [+bogus] sh
    [+pri=99] sh
    [+pri] sh
    [+cpu=arm] sh
    /bin/prog*
    procnto -vv
}
