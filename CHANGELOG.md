# Changelog

## [Unreleased]

- Add the [Simplified Chinese LDE3 port](games/lde3/README.md), a Win32 MSVC target, local configuration, world migration and offline retirement reports. Complete the [save and coverage survey](games/lde3/docs/port.md#coverage) with 11 paired replays and 23,854 entry comparisons. Keep the current pin after the [pcrecomp review](games/lde3/docs/reuse.md).
- Clarify the [port workflow](docs/adding-a-game.md). Keep working through recoverable verification failures and track the post-coverage reuse review separately.

- Add [Sango](games/sango1/README.md) and [Sango II](games/sango2/README.md) for Windows x64. Both use the static PE32 lift, a windowed DirectDraw adapter and local DirectSound playback. Complete the [Sango](games/sango1/docs/port.md#coverage) and [Sango II](games/sango2/docs/port.md#coverage) coverage and save surveys. Repeat 102 replays without counters and verify Sango II's three original movies through the local FFmpeg decoder.

- Add a Windows x64 [Rich4 V3.11](games/rich4/README.md) static port with local DirectDraw surfaces, CP950 text and [eight-map save verification](games/rich4/docs/port.md#coverage).
- Isolate the packaging regression's command line so the self-test cannot recursively start itself.

- Add a shared SDL desktop for Win16 ports and enable [Civ2 on Linux x86-64](docs/build.md#civ2-on-linux-x86-64). Keep the Windows backend and pcrecomp pin. Preserve executable permissions on private replay copies.

- Add [EKD2](games/ekd2/README.md) for Windows x64 with a static Win16 translation and CP950 menus. Complete the [coverage and save survey](games/ekd2/docs/coverage.md) across six scenario banks and all 7,001 compiled entries. Keep the [current pcrecomp revision](games/ekd2/docs/port.md#toolchain-review).

- Complete the [Civ2 coverage audit](games/civ2/docs/coverage.md) on Windows x64. Compare all 36,297 compiled entries against x86 and repeat 142 replays without counters. Restore dialog ownership and panel resizing, and add window checks to the porting workflow.

- Require exact 100% All tests after documented dead-code exclusions as well as the save and repeatability checks for Complete. Reopen ports with untested entries.

- Add [Swordman](games/swordman/README.md), the first PE32 game, with a Windows x64 static host, local data access without a disc and menu-driven save tests. Credit dispatched PE aliases at their requested addresses.
- Extend the [Swordman survey](games/swordman/docs/coverage.md) across 36 stage scripts and compare all 3,734 compiled entries against x86. Verify alias reporting with a game-free PE32 fixture and [retain the current pcrecomp revision](games/swordman/docs/port.md#toolchain-review).

- Pin the [Windows fork](https://github.com/soarqin/pcrecomp/commit/c67cc094fe8264dc22783282f63ca9be243ff34b) and run its NE and Win16 host checks with the PE32 fixture.

- Define the save survey, evidence review and verified handoff to a dedicated pcrecomp fork branch. Migrate clean legacy checkouts and preserve local work.

- Split coverage into ordinary runs, menu-loaded prepared saves, direct entries and independent comparisons. Report the additional addresses contributed by each group.
- Run asset-free game test modules with the toolchain self-test.

- Add the optional original Win16 frame comparison, address-based coverage deltas and repeat-run checks.
- Extend Civ2 through turn 100, diplomacy, defeat, retirement and three scenarios. Verify a Windows Arm64 cross-build.

## [0.1.0] - 2026-12-30

- Adapted the DOS Ports desktop builder, isolated verification, coverage reports and source-only release workflow for Win16 NE and i386 PE32.
- Added an experimental Chinese Civilization II port and an asset-free PE32 test program. Players supply all originals.
