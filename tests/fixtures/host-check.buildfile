# Buildfile for --check-host tests.
# /bin/real-app exists in the test's temp dir; the other two do not.
/bin/real-app = real-app
/bin/missing-app = missing-app
/bin/var-app = ${QNX_TARGET}/bin/app
