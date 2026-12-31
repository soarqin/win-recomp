#!/bin/sh
# The pinned dt16 harness uses unsigned long for its 32-bit memory checksum.
if [ "${WINPORT_DT16_ILP32:-}" = 1 ]; then
    set -- -target x86-linux-musl -static "$@"
fi
exec "$WINPORT_ZIG" cc -fwrapv -fno-math-errno -fno-strict-aliasing -fno-sanitize=undefined "$@"
