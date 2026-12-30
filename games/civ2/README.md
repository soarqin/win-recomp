# 席德·梅尔的文明II中文版

## Description

This experimental port of Sid Meier's Civilization II uses the Chinese Win16 release. Players supply the original installation, including `PREREQ`. Neither this repository nor its releases include game data or a compiled game. See the [port notes and limitations](docs/port.md), [changelog](CHANGELOG.md) and [Windows Ports](../../README.md).

## Build

```powershell
.\build.cmd civ2 --game "D:\Games\Civ2"
```

Keep `Civ2Port.exe` and `mem_image.bin` together. Put a copy of the installation in a folder named `game` beside them. Start `Civ2Port.exe`. On the first run select Chinese and confirm the original game's option to play without additional CD media. An optional FFmpeg executable enables the original AVI movies. See [media and controls](docs/port.md#running-and-controls) for disc and sound settings. See [Build](../../docs/build.md) for testing options.

## CREDIT

MicroProse and the original creators retain rights to the game. [pcrecomp](https://github.com/sp00nznet/pcrecomp) provides the NE lifter and Win16 host.

## LICENSE

Adapter code is covered by the [project license](../../LICENSE). The original game and locally derived content remain with their rights holders.
