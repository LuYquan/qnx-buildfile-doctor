# Valid buildfile: duplicate target resolved with +dupignore.
#
# mkifs 8.0: with +dupignore the second copy is dropped silently.
# Expected result: exactly one S005 warning, no errors.

[+dupignore] /etc/motd = /etc/motd
[+dupignore] /etc/motd = /etc/motd
