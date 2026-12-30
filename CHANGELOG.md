# Changelog

## [Unreleased]

- Require exact 100% All tests after documented dead-code exclusions as well as the save and repeatability checks for Complete. Reopen ports with untested entries.

- Pin the [Windows fork](https://github.com/soarqin/pcrecomp/commit/c67cc094fe8264dc22783282f63ca9be243ff34b) and run its NE and Win16 host checks with the PE32 fixture.

- Define the save survey, evidence review and verified handoff to a dedicated pcrecomp fork branch. Migrate clean legacy checkouts and preserve local work.

- Split coverage into ordinary runs, menu-loaded prepared saves, direct entries and independent comparisons. Report the additional addresses contributed by each group.
- Run asset-free game test modules with the toolchain self-test.

- Add the optional original Win16 frame comparison, address-based coverage deltas and repeat-run checks.
- Extend Civ2 through turn 100, diplomacy, defeat, retirement and three scenarios. Verify a Windows Arm64 cross-build.

## [0.1.0] - 2026-12-30

- Adapted the DOS Ports desktop builder, isolated verification, coverage reports and source-only release workflow for Win16 NE and i386 PE32.
- Added an experimental Chinese Civilization II port and an asset-free PE32 test program. Players supply all originals.
