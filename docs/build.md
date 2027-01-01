# Build and test

## One command

From a writable checkout, double-click `build.cmd` on Windows or `build.command` on macOS to open the Chinese build window. Choose a port, original folder, target and optional native tests. On Linux use `./build.sh`. Run one build per checkout at a time.

```powershell
.\build.cmd --self-test
.\build.cmd civ2 --game "D:\Games\Civ2" --test
.\build.cmd civ2 --game "D:\Games\Civ2" --verify --coverage
.\build.cmd civ2 --game "D:\Games\Civ2" --verify
```

The first command requires no game. It runs the offline checkout, coverage and staging tests, the synthetic NE code map and PE32 arithmetic fixture, and the pinned differential checks. On Windows it also builds and runs `tools/ne/win16_host_test.c` from the fork with the managed Zig compiler. Missing optional IDA comparisons are printed as skips. The source-only release ZIP includes the builders and port adapters. Use the complete repository for tests. A build reads only a matching revision. The [Civ2 instructions](../games/civ2/docs/port.md) list the files to retain, including `PREREQ`.

| Option | Effect |
| --- | --- |
| `--game PATH` | Required original installation, outside the output tree |
| `--generate-only` | Validate, lift and stop before game compilation |
| `--target TRIPLE` | Select a target allowed by the game package. Tests require the native target |
| `--debug` | Separate Debug CMake tree |
| `--package-assets` | Stage private assets in a new ignored `assets-*` directory |
| `--test` | Run the port's short smoke suite on a copy |
| `--test --reference` | On Windows, run smoke and compare selected frames with an unmodified Win16 original when the port supplies a reference helper |
| `--verify` | Run CPU, MMX, replay and port regression checks, including smoke |
| `--coverage` | With `--verify`, collect guest entries. Incompatible with installation |
| `--install` | After successful requested tests, copy the executable, its local image if needed and notices into the installation. Refuse conflicting files |

The normal output is `.work/<id>/<host>/<target>/release/bin/`. Civ2, [Rich4](../games/rich4/README.md) and Swordman each require their own executable and `mem_image.bin` plus the original files. Keep the matching executable, image and notices together. For a private local layout, put a **copy** of the required data in a folder named `game` beside them. Do not share it. The builder never auto-installs. Keep the original installation out of Git, including copies of saves and screenshots.

### Civ2 on Linux x86-64

Use a Linux checkout on a writable filesystem. Under WSL 2, keep the checkout and its private `.work/` in the distribution's home directory. The original installation can remain on a Windows drive. A native build needs a system C compiler and development packages for SDL2, SDL2_ttf, Fontconfig and Wine's Windows headers. On Ubuntu 24.04 these are `clang`, `pkg-config`, `libsdl2-dev`, `libsdl2-ttf-dev`, `libfontconfig1-dev` and `libwine-dev`. Install a Simplified Chinese font such as `fonts-noto-cjk`. The Wine headers provide declarations only. The ELF executable calls the shared desktop directly.

If the development headers are absent, Ubuntu users can extract just the header package locally. Run the following from the checkout.

```sh
mkdir -p .work/deps
(cd .work/deps && apt-get download libwine-dev && dpkg-deb -x libwine-dev_*_amd64.deb wine-dev)
CC=clang sh build.sh civ2 --game /mnt/d/Games/Civ2 --test
CC=clang sh build.sh civ2 --game /mnt/d/Games/Civ2 --verify --coverage
CC=clang sh build.sh civ2 --game /mnt/d/Games/Civ2 --verify
```

Use the actual path to the Chinese installation. The builder selects `x86_64-linux-gnu` on Linux x64. A Windows cross-build still takes `--target x86_64-windows-gnu`. Host tools and the small comparison probes continue to use the managed Zig. The pinned instruction checker stores its 32-bit memory checksum in C `unsigned long`. Linux x64 verification compiles that checker alone as a static i386 executable, so the kernel must support i386 execution. The game and its compiled-entry comparisons run as native x86-64 code.

For play, copy `Civ2Port`, `mem_image.bin` and `NOTICES.txt` from `.work/civ2/linux-x86_64/x86_64-linux-gnu/release/bin/` into a new private folder. Copy the game files into its `game/` subdirectory. Keep the files writable and independent of the original installation. Run `./Civ2Port` from that folder using a graphical session such as WSLg. Set `WINPORT_FONT` to a trusted local font file to override Fontconfig. Replays use an offscreen desktop. The [Linux port notes](../games/civ2/docs/port.md#linux-x86-64) describe interactive checks and limitations.

### Sango on Windows x64

Use the matching game and local media described in the [Sango](../games/sango1/docs/port.md) or [Sango II](../games/sango2/docs/port.md) notes. Both run in a resizable window. Keep the two private builds in separate directories because each has a different `mem_image.bin`. Use `--package-assets` and copy the contents of the printed asset directory into a `game` folder next to the matching executable. Keep saves with that copy. The original DirectX setup programs are unnecessary.

Sango II uses FFmpeg to read the original extensionless Indeo 5 AVI files. Keep all three movies and install an FFmpeg build supporting `indeo5` on PATH. Alternatively, set `WINPORT_FFMPEG` to the full path of the executable. Escape skips the current movie. The comparison suite uses a verification-only harness to play both endings. Run a regular build or `--test` after verification to produce the player without that harness.

```powershell
.\build.cmd sango1 --game "D:\Games\Sango1" --test
.\build.cmd sango2 --game "D:\Games\Sango2" --test
```

### Swordman on Windows x64

Use the [supported local-data edition](../games/swordman/docs/port.md). Leave CD 2 unmounted. Install a trusted FFmpeg build with Bink video and audio decoding on PATH, or set `WINPORT_FFMPEG` to its full executable path.

```powershell
.\build.cmd swordman --game "D:\Games\Swordman" --test
.\build.cmd swordman --game "D:\Games\Swordman" --verify --coverage
.\build.cmd swordman --game "D:\Games\Swordman" --verify
```

The smoke test starts without saves. Full verification checks for matching private camp and battle saves and reports skipped cases. Both verification modes run the [compiled entry comparisons](../games/swordman/docs/coverage.md#compiled-entry-comparisons) in a separate process. Retain the two `probes.tsv` paths printed in the logs. The [Swordman audit](../games/swordman/docs/coverage.md#reproduction) checks the exact case set, file and frame parity, and the full inventory against both reports. A partial suite cannot serve as its baseline even if all entry comparisons passed.

When changing an existing port's window or input handling, run `--verify` and review the [window regression checks](adding-a-game.md#window-regression-checks) for interactions the suite misses. Record any untested cases in the port notes.

## Environment and reuse

The launchers pin uv 0.12.13 and check its download SHA-256. uv installs managed Python 3.12, Capstone, pefile, Unicorn, pygit2, CMake, Ninja and Zig from `uv.lock`. Windows uses x64 Python including on Arm. All stay under `.work/tools/<host>/`. Windows targets use the managed compiler. Native [Linux Civ2](#civ2-on-linux-x86-64) also requires a host compiler and development headers. On a Unix checkout without executable mode run `sh build.sh …`. The first run needs access to the uv release, Python packages, pcrecomp, Wine and libmspack. Reuse the same checkout to reuse downloads and Zig caches.

- `cmake/CMakeLists.txt` uses pygit2 to prepare `.work/deps/pcrecomp` from [the Windows fork branch](https://github.com/soarqin/pcrecomp/tree/win-recomp) at [the pin](../cmake/pcrecomp.rev). To seed from a matching local repository, clone it with `git clone --no-hardlinks <local-repository> .work/deps/pcrecomp`, verify the commit and set the new clone's origin to `https://github.com/soarqin/pcrecomp.git` with `win-recomp` tracking `origin/win-recomp`. Do not change the source clone.
- Win16 builds verify the Wine 10.0 specifications cached in `.work/deps/wine-10.0/`, then generate the ordinal map privately using pcrecomp's Wine parser and actual exports from the player's DLLs. The generator passes `PCRECOMP_WIN16_IMPORTS` explicitly. A proprietary IDA ordinal map is unnecessary.
- [libmspack 0.11alpha](https://www.cabextract.org.uk/libmspack/) is a host-side unpacker. The builder checks the source archive, compiles `examples/msexpand.c` with host Zig once and reuses `.work/tools/<host>/msexpand-libmspack-0.11alpha[.exe]`. It understands both KWAJ and SZDD. It never starts WinG or Video for Windows setup.
- On Windows the internal interpreter is `.work\tools\windows-x86_64\venv\Scripts\python.exe`. After provisioning, scripts can import `build` and call `build.prepare()` from the project root. For a reproducible manual rebuild after generation use the managed `cmake --build .work/civ2/win-amd64/x86_64-windows-gnu/release --target Civ2Port`. Return to the launcher after changing inputs, generator, target or test options.
- Cache tools per platform and absolute checkout path. Rebuild the virtual environment when moving a checkout. Keep replay evidence, source installations, game-derived files and any signing material out of shared caches.

### Civ2 verification

Both verification modes run the [compiled NE entry comparisons](../games/civ2/docs/coverage.md#compiled-entry-comparisons) in a separate process and print the private `probes.tsv` path. Keep both reports with the replay logs for the [paired audit](../games/civ2/docs/port.md#reproducing-a-coverage-audit). The optional original-frame check below covers a different set of observations.

### Optional Civ2 playback and reference tools

The verified host uses Simplified Chinese (GBK/936), the Windows desktop and an existing FFmpeg executable. Verify `ffmpeg -version` and `ffmpeg -decoders` for Indeo support. The tested FFmpeg build reports `329157f`. To select another trusted local build, use a full path in the launching shell. The builder does not distribute a decoder. Verification logs a skip when the executable is absent.

```powershell
$env:WINPORT_FFMPEG = (Get-Command ffmpeg.exe).Source
.\build.cmd civ2 --game "D:\Games\Civ2" --test --reference
```

Only the optional reference command fetches [winevdm 0.9.0](https://github.com/otya128/winevdm/releases/tag/v0.9.0). [The reference runner](../games/civ2/tests/reference.py) checks the archive SHA-256 and reuses `.work/reference/otvdm.zip`. It extracts a fresh copy, enables registry redirection and uses an isolated desktop with a job-bound process. No file association or global Win16 installation is needed. The original executable still runs with your user privileges. Use only a trusted original. The port itself uses static code.

Open `.work/civ2/reference-*/index.html` for the offline viewer or read `comparison.csv` in the same folder. A nonzero RGB difference is a measurement for review. A missing, blank or incorrectly sized image fails the run. See [the exact comparison scope](../games/civ2/docs/port.md#original-frame-comparison).

## Desktop targets

The builder knows `x86_64` and `aarch64` paired with `windows-gnu`, `linux-gnu` or `macos`. Each game narrows this matrix. It defaults to the native target when supported, otherwise the first supported target. These are host CPUs. The original input is always Windows NE or i386 PE32. No PE32+ input is accepted.

```sh
./build.sh civ2 --game "/path/to/Civ2" --target x86_64-windows-gnu
```

This produces a Windows program even when invoked on Linux. See [platform status](packaged-platforms.md) before proposing native support. The self-test uses a self-authored PE32 and a deterministic Unicorn comparison. [Swordman](../games/swordman/docs/port.md) adds a real PE32 image and a game-specific Windows host.

### Cross-platform PE32 sanity check

Run `--self-test` first. The following Windows commands reuse its synthetic PE32 and emitted C. Zig builds native executables for the requested targets. The helper executes only a matching local target. On this host the Linux x64 output was also run in Ubuntu under WSL.

```powershell
$python = ".work\tools\windows-x86_64\venv\Scripts\python.exe"
& $python -m common.tests.cross_fixture x86_64-linux-gnu aarch64-linux-gnu x86_64-macos aarch64-macos
wsl.exe --distribution Ubuntu --exec ./.work/selftest/win-amd64/x86_64-linux-gnu/pe_test
```

The program checks EAX and ESP after two calls to the second instruction and a call to the normal entry point. The self-test also checks that each distinct address appears exactly once in the trace. This fixture uses no Windows GUI services. The Civ2 Arm64 build is a separate check, invoked with `.\build.cmd civ2 --game "D:\Games\Civ2" --target aarch64-windows-gnu`.

## Coverage

Each run writes `.work/<id>/run-*/` with a private installation, inputs, logs and checkpoints. New runs never adopt old configuration or saves unless a case specifies them. Use `--verify --coverage` for `coverage-*/blocks.txt`, replay bitmaps, event files, `summary.csv` and `uncovered.md`. Retain the matching run folders. Record the pin, module hashes, host and test versions before changing denominators.

A Win16 entry is an emitted `TRACE_FN` label keyed by NE module and local segment:offset. A PE32 entry is a lifted body or dispatchable alias keyed by image and VA. The historical filename `blocks.txt` is retained. Counts across architectures or DOS ports measure different units. Newly discovered entries change the denominator. Unresolved abort stubs, unimplemented imports and unobserved indirect targets must also be reviewed separately.

Gameplay includes ordinary starts and normal menu loads. Mark scripted bypasses and injected state `special=True`. All tests is the set union of gameplay, special hits and independently compared complete entries, excluding only proven dead entries. The report rejects malformed bitmaps, unknown keys and excluded entries that executed. Instruction samples and shared self-tests never inflate a game's total. `untested.txt` lists eligible addresses outside the union. `compared.txt` records the exact comparison keys. [Complete](adding-a-game.md#completion-checks) requires an empty untested list, exact 100% All tests, the save survey and matching results without counters.

### Repeatability

Retain one log per complete run. Use the same installation, locale and decoder on both runs. Check the process exit status before comparing files. Civ2 makes a new private snapshot for each suite. Immutable binaries, images and media can use hard links to that snapshot. All writable data is copied independently. No links target player files. Reserve extra disk space on volumes that fall back to full copies. Keep the snapshot, logs and replay folders together. The scripts below use the managed interpreter on Windows.

```powershell
.\build.cmd civ2 --game "D:\Games\Civ2" --verify --coverage *> .work\measured.log
.\build.cmd civ2 --game "D:\Games\Civ2" --verify *> .work\regular.log
$python = ".work\tools\windows-x86_64\venv\Scripts\python.exe"
& $python games\civ2\tests\compare_runs.py .work\measured.log .work\regular.log
& $python common\coverage_delta.py .work\civ2\coverage-OLD .work\civ2\coverage-NEW
```

Replace the last two directory names with actual coverage directories. The comparison script checks every input, frame, save and score file, including both copies of restored saves. Inspect any mismatches against the two logs. `contributions.csv` separates ordinary inputs including use of the in-game editor, menu-loaded prepared saves and special entries. `prepared-*.bin` contributes to gameplay. `special-*.bin` contributes only to All tests. If a special run loads a prepared save, its whole bitmap is special. `runs.csv` lists the bitmap name, category and raw hits. The delta command compares raw gameplay entries by module and address, ignores special runs, lists the largest remaining gaps and writes `delta-*.txt` in the newer measurement. A change in the inventory is accounted for separately. Use `summary.csv` for published percentages.

## Maintaining the pin

Use the project's own `.work/deps/pcrecomp`. The fork is `soarqin/pcrecomp`. The dedicated branch `win-recomp` started at the official `sp00nznet/pcrecomp:main` tip `a21419f672449b719a658c2edcc6c2bac198eaab`. The first Windows host change is [`c67cc09`](https://github.com/soarqin/pcrecomp/commit/c67cc094fe8264dc22783282f63ca9be243ff34b). Its history is independent of `dos-recomp`. A checkout created by the old launcher can keep its original remote. The bootstrap helper adds a separate Windows remote if necessary and checks that both the old and the target pins belong to that history before switching. Keep local branches and uncommitted work intact.

1. Check `git status -sb`, `git remote -v` and `git rev-parse HEAD` in the dependency checkout. Verify the configured source, branch and full SHA against `cmake/CMakeLists.txt` and `cmake/pcrecomp.rev`. For future upgrades, fetch official main and the fork, review both architectures and integrate upstream without dropping verified commits. Never force-push or overwrite the DOS branch.
2. Before extracting code require Complete coverage for the same generator and retained pre-extraction results. Keep defect fixes that unblock translation separate, with a minimal reproducer. Establish a fresh baseline after an upstream refresh.
3. Develop on the dedicated branch at the current pin. The launcher allows a dirty dependency at that exact HEAD for local validation. Add a synthetic regression and negative cases in pcrecomp. Run affected upstream tests, `--self-test`, and both game verification modes. Test another affected port when available, or supply a second game-free consumer and state that limitation.
4. Compare the ordered inventory before interpreting any bitmap. Compare each replay by category, input, hit bitmap and observable output. Investigate changes. Reopen In progress for changed coverage or an unexplained regression. Repeat the affected survey before promotion.
5. Publish only the validated toolchain changes on the fork, in a separate commit. Verify its parent, tree and remote branch. Fetch it in a clean checkout before changing the pinned SHA. Rebuild with the published pin and repeat verification and the comparison. Document both pins, test results, owners and the remaining risks. Never include private game evidence in a commit. Handle upstream PRs, tags and releases as separate operations.
