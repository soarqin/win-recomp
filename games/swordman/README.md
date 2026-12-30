# 天地劫 神魔至尊传

## Description

`swordman` is an experimental Windows x64 static port of the Traditional Chinese Win32 release. Supply the original `Sm_win2.exe` (1.0.0.1) and the complete local data directories. The build removes the CD search in its private translation. Leave the ISO unmounted.

See [Windows Ports](../../README.md), [port notes](docs/port.md), [test coverage and save survey](docs/coverage.md) and [changelog](CHANGELOG.md).

## Build

From the repository root, use a trusted FFmpeg installation with Bink support on PATH or set `WINPORT_FFMPEG` to its absolute executable path.

```powershell
.\build.cmd swordman --game "D:\Games\Swordman" --test
```

Use [the private layout](docs/port.md#running) to run without touching your installation. Use the arrow keys to select, Enter to confirm and Esc to cancel or skip an opening movie. The game reads its own Chinese font. Keep private builds, saves and data out of releases.

## CREDIT

- The original executable credits Dynasty Inc.
- [pcrecomp](https://github.com/soarqin/pcrecomp/tree/win-recomp) supplies PE discovery, static translation, the CPU model and replay parser.
- [FFmpeg](https://ffmpeg.org/) decodes locally supplied Bink movies.

## LICENSE

Port code is under the repository [MIT license](../../LICENSE). Game files and third-party components remain the property of their respective rights holders.
