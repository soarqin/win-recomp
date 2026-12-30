# Changelog

## [Unreleased]

- Add the first Win32 game to [Windows Ports](../../README.md). Translate the checked Taiwanese 1.0.0.1 executable and keep resource access local without mounting CD 2.
- Add the Windows x64 window, keyboard, timer, media and save adapters and [menu-driven verification](docs/port.md#coverage).
- Extend the [save survey](docs/coverage.md) to middle chapters, two routes after the ice battle, the turn-limited event and the bonus ending. Check ordinary and prepared saves separately and compare the instrumented and regular builds.
- Recognize the two final information dialogs only when the replay explicitly requests them at the expected tick. Leave interactive dialogs visible.
- Record the Windows x64 save survey with 106 matched replays and 186 checkpoints. Confirm the [pinned lifter output](docs/port.md#toolchain-review) and keep the game-specific host here.
- Test each of the 3,734 compiled entries against x86, including 1,926 separate alias calls. Require matching input and result hashes across both runs and reject missing entries.

[Game README](README.md)
