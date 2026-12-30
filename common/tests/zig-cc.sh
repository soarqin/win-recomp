#!/bin/sh
exec "$WINPORT_ZIG" cc -fwrapv -fno-math-errno -fno-strict-aliasing -fno-sanitize=undefined "$@"
