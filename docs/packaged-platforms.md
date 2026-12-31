# Private builds and distribution

The repository and releases contain **no original games or data**. Every player supplies the original installation. The local memory image, executable, game files and C translated from them are private.

| Host or format | Current support |
| --- | --- |
| Windows x64 | Experimental Civ2 Win16, [Rich4 PE32](../games/rich4/docs/port.md) and [Swordman PE32](../games/swordman/docs/port.md) ports with native regressions. PE32 fixture executes locally |
| Windows Arm64 | Civ2 cross-compiled on Windows x64. PE machine 0xAA64 confirmed. Execution unverified |
| Linux x86-64 | [Civ2](../games/civ2/docs/port.md#linux-x86-64) runs with the shared SDL desktop. Tested under Ubuntu on WSL 2. The PE32 fixture also runs locally |
| Linux Arm64 and macOS | Cross-built the PE32 fixture. Native game builds remain unverified |
| WebAssembly, Android, iOS | Private asset staging only. A working Windows service layer and target integration are still needed |

## Local staging

`--generate-only --package-assets` writes the asset selection under `.work/<id>/assets-*/`. The port chooses what to copy and rejects linked inputs. Copying data into a public artifact is prohibited. Keep mutable configuration and saves separate on every platform. For CD-dependent games provide a private image reader that changes data and audio together. Test cross-disc saves, wrong and missing media, and transitions in both directions without scripted dismissals.

The DOS Ports platform wrappers depend directly on DOS video, input and audio services. Before enabling a new target, integrate its host APIs, private file selection, persistent writable storage, input, text, graphics, pause/resume and sound. Replay representative verified saves and document any limitations.

## Builder release

1. Review all staged paths and the full Git history. Run `python .work/deps/pcrecomp/tools/audit_repo.py .` and inspect the result. Check for game-derived files under innocent names as well.
2. Run `--self-test` and the affected local game suites. Only source and synthetic inputs belong in CI.
3. Align `pyproject.toml`, `uv.lock` and the dated changelog entry. Run `python .github/package.py` on a committed tree. The script takes a source allowlist from `git archive HEAD` and rejects links, binary content and marked translated code. Inspect every ZIP entry, verify its checksum and try the builder in a clean folder.
4. The manual workflow creates a preview artifact. A matching `vX.Y.Z` tag creates a GitHub release with the builder ZIP only. Never upload `.work`, a compiled game, original or extracted DLLs, game-specific test evidence or any local asset package.
