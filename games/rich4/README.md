# 大富翁4 · Rich4

[Changes](CHANGELOG.md) · [Windows Ports](../../README.md) · [Port notes](docs/port.md)

## Description

This experimental port recompiles the Traditional Chinese V3.11 release for
Windows x64. Supply your own [matching installation](docs/port.md#revision).
The game runs in a fixed 640×480 window. Start chooses a standard map.
New Stage opens the other four maps. Use Load to resume a save. The red disk
on the board loads a game and the green disk saves one.

## Build

Run from the repository root.

```powershell
.\build.cmd rich4 --game "D:\Games\Rich4" --package-assets --test
```

Copy `Rich4Port.exe`, `mem_image.bin` and `NOTICES.txt` from
`.work/rich4/win-amd64/x86_64-windows-gnu/release/bin/` into the new
`assets-*` directory printed by the builder. Launch `Rich4Port.exe`.
Alternatively, put a copy of the data in a `game` subdirectory beside the
executable. Use a private writable folder. The game writes `RICH4.CFG` and
`SAVE0.DAT` through `SAVE5.DAT` there. Copy any desired saves separately.
Keep a backup of slot 0, which is overwritten by autosave.

This edition uses local MKF archives and MIDI files. Keep `Over.avi` for
the original media check. The port skips the short AVI placeholders.
Set `WINPORT_NO_AUDIO=1` to mute playback. See the [verification record and
limitations](docs/port.md#coverage) before relying on a save.

## CREDIT

Softstar created the original game. The Windows fork of pcrecomp supplies
the x86 lift. The Swordman port provided the initial Windows host and
entry comparison harness. See [project credits](../../README.md#credit).

## LICENSE

The adapter and tests use the [project license](../../LICENSE).
The original game and all material derived from it remain the property
of their rights holders. Keep your local build private.
