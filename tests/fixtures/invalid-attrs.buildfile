# Invalid buildfile: attribute errors (P002/P003/P004/P005/V*).
# Each line is expected to trigger the rule noted in its comment.

[permss=0755] /bin/a1 = /bin/a1                              # P002 unknown attribute
[code=copy data=copy] /bin/a2 = /bin/a2                      # V016 removed in 8.0
[uid=0] [gid=0] /bin/a3 = /bin/a3                            # P001 multiple groups
[uid=0 uid=1000] /bin/a4 = /bin/a4                           # P004 duplicate attribute
[+optional -optional] /bin/a5 = /bin/a5                      # P005 conflicting boolean
[compress] /bin/a6 = /bin/a6                                  # V025 bare compress
[perms=9999] /bin/a7 = /bin/a7                                # V001 bad perms
[uid=abc] /bin/a8 = /bin/a8                                   # V002 bad uid
[type=symlink] /bin/a9 = /bin/a9                              # V003 bad type
[compress=9] /bin/a10 = /bin/a10                              # V004 bad compress
[autoso=sometimes] /bin/a11 = /bin/a11                        # V005 bad autoso
[ifs_csa=crc32] /bin/a12 = /bin/a12                           # V006 bad ifs_csa
[sha256=deadbeef] /bin/a13 = /bin/a13                         # V007 bad sha256
[sha512=xyz] /bin/a14 = /bin/a14                              # V007 bad sha512
[cksum=abc] /bin/a15 = /bin/a15                               # V008 bad cksum
[mtime=2026-13-40-25:61:61] /bin/a16 = /bin/a16               # V009 bad mtime
[pagesizes=4x] /bin/a17 = /bin/a17                            # V010 bad pagesizes
[phys_align=banana] /bin/a18 = /bin/a18                       # V011 bad phys_align
[image=0x1000,,16M] /bin/a19 = /bin/a19                       # V012 bad image
[chain=0xZZZ] /bin/a20 = /bin/a20                             # V013 bad chain
[virtual=x86_64,raw] /bin/a21 = /bin/a21                      # V014 raw is aarch64le only
[virtual=arm,elf] /bin/a22 = /bin/a22                         # V014 unknown CPU
[virtual=x86_64,pe] /bin/a23 = /bin/a23                       # V014 unknown bootfile
[physical=x86_64,elf] /bin/a24 = /bin/a24                     # V015 physical not implemented
[module=whatever] /bin/a25 = /bin/a25                         # V017 unknown module
[search=] /bin/a26 = /bin/a26                                 # V018 empty search
[search=/lib::/usr/lib] /bin/a27 = /bin/a27                   # V019 empty segment
[keepsection=] /bin/a28 = /bin/a28                            # V020 bad keepsection
[linker=(1;2)ldqnx.so] /bin/a29 = /bin/a29                    # V021 bad linker ids
[drop=foo|] /bin/a30 = /bin/a30                               # V022 empty drop pattern
[mount=relative/path] /bin/a31 = /bin/a31                     # V023 relative mount
[cd=] /bin/a32 = /bin/a32                                     # V024 empty cd
[optional] /bin/a33 = /bin/a33                                # P003 boolean without +/-
[perms] /bin/a34 = /bin/a34                                   # P003 value attribute without value
[+uid=0] /bin/a35 = /bin/a35                                  # P003 value attribute with + prefix
[uid =0] /bin/a36 = /bin/a36                                  # P003 space around '='
