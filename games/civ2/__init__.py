import platform
import sys

TARGETS = ("x86_64-windows-gnu", "aarch64-windows-gnu")
if sys.platform == "linux" and platform.machine() == "x86_64":
    TARGETS += ("x86_64-linux-gnu",)
