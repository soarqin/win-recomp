# Windows Ports

## Description

Windows Ports statically recompiles original Win16 NE and x86 Win32 PE32 programs using the [Windows branch](https://github.com/soarqin/pcrecomp/tree/win-recomp) of pcrecomp at [a fixed revision](cmake/pcrecomp.rev). Each port selects its own host targets. PE32+ games are outside the project scope.

**Players must supply their own original game. Neither the repository nor its releases contain original game data, prerequisite installers, lifted source code, memory images or compiled games. Keep all local game builds private.**

| Game | Build ID | Changes | Gameplay coverage | All tests | Coverage status |
| --- | --- | --- | ---: | ---: | --- |
| [席德·梅尔的文明II中文版](games/civ2/README.md) | `civ2` | [Changelog](games/civ2/CHANGELOG.md) | [47.18%](games/civ2/docs/port.md#coverage) | 100% | [Complete](games/civ2/docs/coverage.md) |
| [三国志孔明传](games/ekd2/README.md) | `ekd2` | [Changelog](games/ekd2/CHANGELOG.md) | [60.83%](games/ekd2/docs/port.md#coverage) | 100% | [Complete](games/ekd2/docs/coverage.md) |
| [侠客游：第三之书 中文版](games/lde3/README.md) | `lde3` | [Changelog](games/lde3/CHANGELOG.md) | [13.83%](games/lde3/docs/port.md#coverage) | 100% | [Complete](games/lde3/docs/port.md#coverage) |
| [大富翁4](games/rich4/README.md) | `rich4` | [Changelog](games/rich4/CHANGELOG.md) | [23.32%](games/rich4/docs/port.md#coverage) | 100% | [Complete](games/rich4/docs/port.md#coverage) |
| [三国群英传](games/sango1/README.md) | `sango1` | [Changelog](games/sango1/CHANGELOG.md) | [39.67%](games/sango1/docs/port.md#coverage) | 100% | [Complete](games/sango1/docs/port.md#coverage) |
| [三国群英传II](games/sango2/README.md) | `sango2` | [Changelog](games/sango2/CHANGELOG.md) | [35.59%](games/sango2/docs/port.md#coverage) | 100% | [Complete](games/sango2/docs/port.md#coverage) |
| [天地劫 神魔至尊传](games/swordman/README.md) | `swordman` | [Changelog](games/swordman/CHANGELOG.md) | [35.86%](games/swordman/docs/port.md#coverage) | 100% | [Complete](games/swordman/docs/coverage.md) |

Coverage counts [guest code entries](docs/build.md#coverage). **Complete** requires [all completion checks](docs/adding-a-game.md#completion-checks), including exact 100% in All tests after proven dead code exclusions. Gameplay has no percentage threshold. All ports are experimental. See the [Civ2](games/civ2/docs/port.md), [EKD2](games/ekd2/docs/port.md), [LDE3](games/lde3/docs/port.md), [Rich4](games/rich4/docs/port.md), [Sango](games/sango1/docs/port.md), [Sango II](games/sango2/docs/port.md) and [Swordman](games/swordman/docs/port.md) notes and the [project changelog](CHANGELOG.md).

## Build

On Windows, double-click `build.cmd` to choose the game and its installation, or run the following from the project folder.

```powershell
.\build.cmd civ2 --game "D:\Games\Civ2"
.\build.cmd ekd2 --game "D:\Games\EKD2"
.\build.cmd lde3 --game "D:\Games\LDE3" --package-assets
.\build.cmd rich4 --game "D:\Games\Rich4"
.\build.cmd sango1 --game "D:\Games\Sango1"
.\build.cmd sango2 --game "D:\Games\Sango2"
.\build.cmd swordman --game "D:\Games\Swordman"
```

Linux and macOS use `./build.sh` with the same options. On macOS, `build.command` opens the build window. Civ2 defaults to a [native Linux x86-64 build](docs/build.md#civ2-on-linux-x86-64) on that host. The table above records the Windows baseline. See [the Linux results](games/civ2/docs/port.md#linux-x86-64) separately. Other ports still target Windows. Sango II needs FFmpeg with Indeo 5 support for movies. Swordman needs FFmpeg for local Bink playback and runs without mounting CD 2. The first run downloads the pinned tools into `.work/`.

[LDE3](games/lde3/README.md) uses the MSVC Win32 bridge. Install Visual Studio with the C++ desktop workload and the x86 build tools on Windows. See [Build](docs/build.md), [Adding a game](docs/adding-a-game.md), [Port reference](docs/port-reference.md) and [Packaged platforms](docs/packaged-platforms.md).

## CREDIT

- [DOS Ports](https://github.com/soarqin/dos-recomp) contributed the build launchers, GUI, coverage reporting and development workflow.
- [pcrecomp](https://github.com/sp00nznet/pcrecomp) supplies the x86 lifters, Windows services and reference tests. [Wine](https://www.winehq.org/) provides Win16 ordinal specifications.
- [uv](https://docs.astral.sh/uv/), [CMake](https://cmake.org/), [Ninja](https://ninja-build.org/) and [Zig](https://ziglang.org/) build the tools and games. [libmspack](https://www.cabextract.org.uk/libmspack/) expands local prerequisites.
- [winevdm](https://github.com/otya128/winevdm) runs optional original-frame checks. [FFmpeg](https://ffmpeg.org/) decodes player-supplied Indeo and Bink movies locally.
- [Capstone](https://www.capstone-engine.org/), [pefile](https://pypi.org/project/pefile/) and [Unicorn](https://www.unicorn-engine.org/) support analysis and differential testing.
- The portable desktop uses SDL2, SDL2_ttf, Fontconfig and Wine's C declarations. The [runtime design](docs/portable-runtime.md) describes the boundaries between guest code and host services.

## LICENSE

The project code uses the [MIT License](LICENSE). Third-party components retain their respective licenses. Original game contents and the game material in local builds belong to their respective rights holders.
