# 侠客游：第三之书 中文版

## Description

This experimental Windows port statically translates the GBK 1.0.5 localization of Lunatic Dawn, The 3rd Book (EXE 1.0.8.3). Supply the original installation. Run the private build offline without the disc. With the original templates installed, retirement produces local reports in `web/Ending/Output`. Browser launches, online publishing, network services and network card battles are disabled.

[Windows Ports](../../README.md) · [Changes](CHANGELOG.md) · [Port notes and coverage](docs/port.md) · [pcrecomp review](docs/reuse.md)

## Build

Use Windows with Visual Studio 2022, the Desktop development with C++ workload, MSVC x86 tools and a Windows SDK. From the repository root run

```powershell
.\build.cmd lde3 --game "D:\Games\LDE3" --package-assets --test
```

Copy `LDE3Port.exe`, `mem_image.bin` and `NOTICES.txt` from the printed binary directory into the printed private assets directory. Start `LDE3Port.exe` there. Enter your own offline user ID in the game on first launch. No online account is required for the tested game paths.

Keep `lde3.cfg`, `lde3.ini` and the entire `saves` folder together when moving the game. Preserve file modification times. See [importing an existing world](docs/port.md#importing-an-existing-world) before moving an original save. The game writes on exit. Back up your world before testing.

## CREDIT

ARTDINK created the original game. The Simplified Chinese localization is credited in the supplied installation notes. [pcrecomp](https://github.com/soarqin/pcrecomp/tree/win-recomp) supplies the PE32 analysis, static lifter, native32 bridge and replay support.

## LICENSE

The port code uses the [MIT License](../../LICENSE). Original game files, the localization and private builds remain with their respective rights holders.
