# 三国志孔明传 (EKD2)

## Description

This experimental Windows x64 port statically recompiles the Traditional Chinese Win16 edition. It uses the original program's menus, scripts, battles and save format. See the [port notes](docs/port.md), [save survey](docs/coverage.md), [changelog](CHANGELOG.md) and [project overview](../../README.md).

## Build

Keep your original installation intact. Use the checked `EKD2.EXE` and the adjacent E2 data, ZIKU.16P, WAV, AVI and help files. The old WinG and Video for Windows installers are unnecessary. On Windows run the following from the project root.

```powershell
.\build.cmd ekd2 --game "D:\Games\EKD2" --test
```

The release directory is `.work/ekd2/win-amd64/x86_64-windows-gnu/release/bin/`. Keep `Ekd2Port.exe`, `mem_image.bin` and `NOTICES.txt` together. Place a copy of the original files in the adjacent `game` subfolder. The [build guide](../../docs/build.md) describes private staging with `--package-assets`. Launch `Ekd2Port.exe`. Use the game folder for E2S saves.

The port uses Windows MCI for movie timing and PCM. For Cinepak video, put FFmpeg on PATH or set `WINPORT_FFMPEG` to its full executable path. Keep the original movie names. If `@ND.AVI` is missing, the port looks for `END.AVI`. The tested installation has no audio CD. No game content is downloaded or redistributed. Keep local builds and test artifacts private.

## CREDIT

KOEI created the original game. [pcrecomp](https://github.com/soarqin/pcrecomp/tree/win-recomp) provides the static translator and Win16 host. The verification suite reuses the project's [NE comparison probe](../civ2/tests/paths.py). [FFmpeg](https://ffmpeg.org/) decodes local movie images.

## LICENSE

Port code uses the project [MIT license](../../LICENSE). Third-party software and the player's original files retain their respective licenses and ownership.
