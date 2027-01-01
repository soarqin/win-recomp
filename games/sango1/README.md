# 三国群英传 (Sango)

## Description

An experimental Windows x64 static port of the V1.3 game. It translates the original x86 executable into C, links a native windowed host and reads the player's local files. See the [port notes](docs/port.md), [changelog](CHANGELOG.md) and [Windows Ports](../../README.md).

## Build

Keep `Sango.exe`, `Sango.PAK`, `MOVIE/` and `music/` together. Use the revision in the [input notes](docs/port.md#input). Run from the repository root.

```powershell
.\build.cmd sango1 --game "D:\Games\Sango1" --package-assets --test
```

Open `.work/sango1/win-amd64/x86_64-windows-gnu/release/bin/`. Keep `Sango1Port.exe`, `mem_image.bin` and `NOTICES.txt` together. Copy the printed private assets folder alongside them as `game` and start `Sango1Port.exe`. Keep the two games in separate folders. Saves are written under `game/SAVES/`. Escape skips the opening movie. The [build guide](../../docs/build.md) describes verification and installation.

## CREDIT

Odin Soft developed the original game. [pcrecomp](https://github.com/soarqin/pcrecomp/tree/win-recomp) supplies the static x86 translation and replay parser. The Windows host builds on the [Swordman port](../swordman/README.md).

## LICENSE

The port code uses the repository [MIT License](../../LICENSE). The original game belongs to its rights holders. Supply your own copy and keep all builds, data and local evidence private.
