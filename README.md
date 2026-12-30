# Windows Ports

## Description

Windows Ports statically recompiles original Win16 NE and x86 Win32 PE32 programs using the [Windows branch](https://github.com/soarqin/pcrecomp/tree/win-recomp) of pcrecomp at [a fixed revision](cmake/pcrecomp.rev). Each port selects its own host targets. PE32+ games are outside the project scope.

**Players must supply their own original game. Neither the repository nor its releases contain original game data, prerequisite installers, lifted source code, memory images or compiled games. Keep all local game builds private.**

| Game | Build ID | Changes | Gameplay coverage | All tests | Save-based verification |
| --- | --- | --- | ---: | ---: | --- |
| [席德·梅尔的文明II中文版](games/civ2/README.md) | `civ2` | [Changelog](games/civ2/CHANGELOG.md) | [46.10%](games/civ2/docs/port.md#coverage) | 46.15% | [Complete](games/civ2/docs/coverage.md) |

Coverage counts [guest code entries](docs/build.md#coverage). Complete records the single-player save survey on Windows x64. The first Win16 port is experimental. See [current limitations](games/civ2/docs/port.md) and the [project changelog](CHANGELOG.md).

## Build

On Windows, double-click `build.cmd` to choose the game and its installation, or run the following from the project folder.

```powershell
.\build.cmd civ2 --game "D:\Games\Civ2"
```

Linux and macOS use `./build.sh` with the same options. On macOS, `build.command` opens the build window. Civ2 currently targets Windows. On other systems specify a Windows target to cross-compile. The first run downloads the pinned tools into `.work/`.

See [Build](docs/build.md), [Adding a game](docs/adding-a-game.md), [Port reference](docs/port-reference.md) and [Packaged platforms](docs/packaged-platforms.md).

## CREDIT

- [DOS Ports](https://github.com/soarqin/dos-recomp) contributed the build launchers, GUI, coverage reporting and development workflow.
- [pcrecomp](https://github.com/sp00nznet/pcrecomp) supplies the x86 lifters, Windows services and reference tests. [Wine](https://www.winehq.org/) provides Win16 ordinal specifications.
- [uv](https://docs.astral.sh/uv/), [CMake](https://cmake.org/), [Ninja](https://ninja-build.org/) and [Zig](https://ziglang.org/) build the tools and games. [libmspack](https://www.cabextract.org.uk/libmspack/) expands local prerequisites.
- [winevdm](https://github.com/otya128/winevdm) runs optional original-frame checks. [FFmpeg](https://ffmpeg.org/) decodes player-supplied Indeo movies locally.
- [Capstone](https://www.capstone-engine.org/), [pefile](https://pypi.org/project/pefile/) and [Unicorn](https://www.unicorn-engine.org/) support analysis and differential testing.

## LICENSE

The project code uses the [MIT License](LICENSE). Third-party components retain their respective licenses. Original game contents and the game material in local builds belong to their respective rights holders.
