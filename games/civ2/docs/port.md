# Chinese Civilization II

## Original installation

Use the Chinese Windows 3.x edition. Keep the complete original folder, including `PREREQ`, `tutorial.sav`, the resource DLLs, localized text, GIFs and media directories. `CIV2MAP.EXE` and `DELEVENT.EXE` are separate utilities. The builder uses [the revision manifest](../generate.py) and checks these inputs before lifting.

| Module | SHA-256 | Global segments |
| --- | --- | --- |
| SMEDSNET.DLL | `a1bb992c239154e1d17e44831439b28faa1039f8f7a1ac9195003fa727a8edfd` | 1–3 |
| TIMERDLL.DLL (CALLBACK) | `8c53ca7974ee05ba9b12cdf1368d5669a2eddd32eb81d36347ee3be8b80f1287` | 4–7 |
| CIV2.EXE | `4a6b4d0ee94d166c12708003fb1929e5f7998be40467e20e67cb6a0f23f7a922` | 8–242 |

The EXE is NE, linker 6.1, with 85 code and 150 data segments. Its local entry is 001:0000. The three-module translation enters at global 008:0000 with stack and DGROUP in selector 242. The host starts each DLL first. TIMERDLL exports are looked up at run time. Omitting that module caused an application error when a loaded game requested timers.

`PREREQ/VFW_INST/AVIFILE.DL_` and `MSVIDEO.DL_` use KWAJ, while `PREREQ/WING/WING.DL_` uses SZDD. [The local libmspack tool](../../../docs/build.md#environment-and-reuse) decodes all three into temporary staging files. The generator reads exports and callee cleanup sizes. These system DLLs are never installed or executed. WinG procedures dispatch to host C. An initial warning about extra CD content is normal without the disc. Use the game's own option to continue.

## Running and controls

Use [the builder](../../../docs/build.md) and a private directory with `Civ2Port.exe`, `mem_image.bin` and `NOTICES.txt` beside `game/` containing a copy of your installation. Use Simplified Chinese ANSI (936) on Windows. Start the executable and choose Chinese. Enter accepts a dialog, B founds a city with an active settler, Ctrl+S opens Save and Ctrl+R offers retirement. Select files in the private game root. Subdirectories under `SCENARIO` also support `.SCN` and `.sav`. Keep a scenario save beside its rules. Writes include root and scenario `.sav` files, profiles and `HALLFAME.DAT`. Keep backups.

- The PCM bridge translates Win16 headers, copies buffers, processes completion on the guest thread and uses the default wave output device. To run with the game's no-device fallback, set `WINPORT_NO_AUDIO=1`. Standard replays exercise the queue without emitting audio. The no-device case must still reach the menu.
- [Optional FFmpeg setup](../../../docs/build.md#optional-civ2-playback-and-reference-tools) enables Indeo playback. Windows AVIFile supplies the streams. A private decoder pipe converts video to an indexed WinG surface. If the game only queries its PCM track, the adapter plays the original samples and stops on close. Compressed audio, unusually large tracks and other codecs remain unverified. The tested intro contains 1,380 video frames at 15 fps and 2,028,600 PCM sample frames at 22,050 Hz. The test consumes the full track without audible output and checks a rendered 640×240 frame, late decode progress and menu return.
- An optical drive can supply the original CD. For a private copy of the data track set `$env:WINPORT_CD = "X:\CIV2"` or use the disc root. This exposes the directory as guest drive D. The test points it at a fresh player-supplied installation to exercise the media probe. Real audio CD tracks, disc changes and physical drive playback have not been verified. No music or media is fetched.
- The interactive game uses the host clock. Tests use fixed DOS and BIOS dates and a 16 ms guest clock. In verification builds the two periodic UI timers follow the replay poll counter. Other native timers still run asynchronously. An independent silent 22,050 Hz stereo device probe reached WHDR_DONE and closed cleanly. Real speaker output, lip sync and every cutscene still need listening tests.

## Window management

The startup menu and setup dialogs are modal. While Civ2 disables the frame, its menu cannot start another command. The frame's close button cancels the active setup dialog through the game's Escape handler. During play the original exit question still appears. Choosing No keeps the session open. Choosing Yes closes the frame and its owned windows, then ends the process on the next message poll.

The Win16 host reports window rectangles relative to the frame's client origin. Civ2 compares those rectangles with the point in `WM_NCHITTEST`. The adapter converts the point on entry and reverses the conversion for the native default procedure. The game still chooses the title, resize edges and client area. For panel stacking and tracking limits, the adapter passes Win16 copies of `WINDOWPOS` and `MINMAXINFO` to the original handlers.

Each panel can grow to the frame's client area, up to 2048 × 1536, subject to its own minimum size. Three 3840 × 2160 panels exhausted the 24 MiB guest heap in a tutorial replay. The port reserves reusable blocks of up to 3 MiB for the indexed surfaces and leaves 2 MiB for other allocations when growing the pool. If a resize cannot fit, the panel keeps its size.

The [window checks](../tests/windows.h) run on private desktops during `--verify`. They exercise the startup menu, world setup, tutorial panels after a frame move, stacking, repeated and oversized resize requests, both answers to the exit question and process termination. These two processes exit through the window manager and are independent of the save survey. The checks use Windows messages and window positions. Physical mouse tracking across monitors and mixed DPI remain unverified. The dialog policy, session flag cleared by 53:007B and WinG budget belong to this revision of Civ2. The pcrecomp pin is unchanged.

## Original frame comparison

```powershell
.\build.cmd civ2 --game "D:\Games\Civ2" --test --reference
```

The smoke test first checks the ordinary 640×480 layout. [The reference test](../tests/reference.py) then launches the same compiled program on a second private desktop using the host's display metrics. It starts the unchanged Win16 executable on a separate isolated desktop under the pinned winevdm. The helper accepts only windows of its own process, waits for the required client size and skips the movie backdrop. It sends Enter at each dialog transition. The pair of runs uses the same Windows fonts and Chinese code page. It compares the raw BGR channels, ignoring the unused fourth byte. No rescaling or ignored text regions are used.

On this host all **13 windows matched across 1,417,440 pixels**. The set includes language, herald and CD notices, the main menu, world size, difficulty, opponents, barbarians, rules, gender, tribe, leader name and city style. The larger original menu measured 320×306. The ordinary 640×480 run uses a 220×241 menu. A private desktop with matching metrics resolved that discrepancy. A missing name selection exposed the need for a native edit control, Win16 message translation and matching edit margins. Open `index.html` in the printed reference directory to compare side by side, toggle individual frames or overlay differences. The page reads the two local sets of BMPs. The retained published-pin comparison is `reference-p8u_i4nt/index.html` under the private Civ2 work directory. Keep their relative paths unchanged. All bitmaps, the page and `comparison.csv` stay under `.work/civ2/`.

This comparison uses the original under winevdm on modern Windows. It does not establish identical behaviour on Windows 3.1, in combat, on the campaign map or in animated scenes. A private test navigated to the original file picker and populated the turn 100 filename. The picker stayed open on confirmation. Compatibility with the original save loader remains unverified.

## Coverage

### Current measurement

**Coverage status is In progress.** All tests still lacks 19,995 entries. Start with the untested entries in the first code segment and compare their translated paths. Windows x64, Chinese 2.7.8l Scenario Editor build of 21 October 1997. The 142-process single-player survey covers **17,126 / 37,141 gameplay entries (46.11%)** and **17,146 / 37,141 in All tests (46.16%)**. No exclusions or whole-entry comparisons. The 9,092 instruction comparisons against Unicorn, CPU, MMX and replay tests run separately.

| Input | Processes | Distinct hits in group | Added | Cumulative hits |
| --- | ---: | ---: | ---: | ---: |
| Ordinary menus, in-game editors, maps and original saves | 118 | 16,400 | 16,400 | 16,400 |
| Prepared saves loaded through the menu | 18 | 9,129 | 726 | 17,126 |
| Special entry and substituted event scripts | 6 | 8,828 | 20 | 17,146 |

| Module | Gameplay | All tests | Eligible | Gameplay gaps |
| --- | ---: | ---: | ---: | ---: |
| SMEDSNET | 66 | 66 | 764 | 698 |
| CALLBACK | 67 | 67 | 351 | 284 |
| CIV2 | 16,993 | 17,013 | 36,026 | 19,033 |
| Total | 17,126 | 17,146 | 37,141 | 20,015 |

The current build uses the [dedicated Windows fork commit](https://github.com/soarqin/pcrecomp/commit/c67cc094fe8264dc22783282f63ca9be243ff34b). The [gap review](coverage.md) covers all 89 code segments, 37 scenario save/reload pairs, 11 standalone maps, the custom world settings, city and settler controls, conquest and the two controlled script actions. [Campaign coverage by input](#campaign-coverage-by-input) documents other save changes and the direct ship display. This survey and the historical reuse review remain evidence for that build. Recheck reuse after reaching 100% All tests and repeating the paired runs.

### Retained measurements

All paths are relative to the private `.work/civ2/` directory. These batches use the same 37,141 addresses.

| Cases | Gameplay | All tests | Report | Change |
| ---: | ---: | ---: | --- | --- |
| 16 | 13,122 | 13,122 | `coverage-on0ocw86` | Tutorial through turn 100 and three scenarios |
| 38 | 15,057 | 15,060 | `coverage-cp024lqj` | Editors, diplomacy, wonder boundary and spacecraft |
| 45 | 15,433 | 15,436 | `coverage-p0_eo3zf` | Kyoto, WWII reports and automatic retirement |
| 130 | 17,064 | 17,090 | `coverage-jgck4943` | All scenarios, events, city controls and conquest |
| 142 | 17,121 | 17,141 | `coverage-w6a649zl` | Map batch and pre-extraction baseline |
| 142 | 17,121 | 17,141 | `coverage-zp8dbe1t` | Local Win16 host extraction |
| 142 | 17,121 | 17,141 | `coverage-kkx14idd` | Published pin `c67cc09` |
| 142 | 17,126 | 17,146 | `coverage-l5d52qle` | Window management on the same pin |

The window update adds five net gameplay hits in local CIV2 segments 74–79. The two separate window checks do not contribute to these totals.

Before the window update, the 142 cases gained 1,688 gameplay entries relative to the 45-case set without losing any earlier gameplay addresses. The old 45-case measurement used `f7aa4db1528c87ef63e4877f619307913e577944`. Repeating those cases at official main `a21419f672449b719a658c2edcc6c2bac198eaab` preserved the gameplay hit set. Four ending screens changed along a 16-pixel scrollbar strip and 13 embedded selector words in the Alien event save changed after the host update. This comparison matched 506 of 510 frames and 70 of 71 state files. The same-sized save and matching coverage do not prove compatibility with the original loader. We retained both measurements and established a fresh baseline on the new host. No bytes or screen areas are masked in the extraction comparison.

### Previous baseline

Windows x64, Chinese 2.7.8l Scenario Editor build of 21 October 1997, pcrecomp `f7aa4db1528c87ef63e4877f619307913e577944`. The previous 16 retained gameplay replays reached **13,122 / 37,141 entries (35.33%)**. All tests also reached 35.33%. No exclusions, special entries or whole-entry comparisons were used. The six separate x86 instruction checks used two vectors per instruction in CIV2 segments 2, 28, 55 and 79, TIMERDLL segment 2 and SMEDSNET segment 1. All 9,092 comparisons agreed with Unicorn. These are instruction checks outside the entry counts.

| Module | Gameplay hits | Eligible | Unreached |
| --- | ---: | ---: | ---: |
| SMEDSNET | 66 | 764 | 698 |
| CALLBACK | 63 | 351 | 288 |
| CIV2 | 12,993 | 36,026 | 23,033 |
| Total | 13,122 | 37,141 | 24,019 |

Use [the repeat-run instructions](../../../docs/build.md#repeatability) with `--verify --coverage` followed by `--verify`. The measured inventory, per-run bitmaps, events and gaps are retained privately in `.work/civ2/coverage-on0ocw86/`. See `.work/civ2/coverage-check.log` and `.work/civ2/plain.log` for the corresponding run paths. Running [the comparison script](../tests/compare_runs.py) on those logs confirmed byte-for-byte matches across 167 screenshots, 19 save and score files and all 16 event scripts. The optional original comparison has its own log and outputs. Tests require the unmodified tutorial, Rome, WWII and Alien scenarios from this edition.

### Inventory changes

The previous four-run baseline was 6,301 / 37,155 (16.96%) in `coverage-jnwoomrz`. [The local linker adapter](../link.py) checks the NE fixups and entry boundaries around two data tables at CIV2-local `028:D24A–D39F` and `055:0000–001B`. Disassembling those data as code produced spurious targets `028:D394` and `055:010E`. The corrected inventory drops 14 never-executed entries and adds none. Zero unresolved direct call targets remain. This does not prove discovery of all indirect targets.

Comparing shared addresses with [the delta tool](../../../common/coverage_delta.py) shows 6,824 newly reached entries. Three old entries at `077:534E`, `077:535E` and `077:5538` near the fallback window procedure no longer execute after the edit control change. The no-audio case retains the device-error path in segment 79. Repeated exploratory runs also showed six variable WWII entries at `023:1CBB–1D18`. Only the named measurement is counted.

### What the replays cover

1. Two launches check the Chinese dialogs and menu with a PCM device and with no output device. A third creates a world, chooses the tribe, accepts the ruler name, chooses architecture and reaches the map.
2. Load `tutorial.sav` through the menu and save. In a clean process, load only that new save, compare the guide and map, found Washington and change production. The replay checks the city sound, next turn and research before saving again.
3. Load the second save for F1–F12. Other fresh runs visit game and graphics options, tax rates, palace, city lookup, revolution, government selection and voluntary retirement.
4. Play the Alien, Rome and WWII scenarios. The Alien test requires the scenario's own graphics, rules and events. WWII includes combat audio, spy reports and a return to the map. WinG disposal, palette and window handle reuse protect long sessions.
5. Advance the tutorial to turn 100 by ordinary key input. Check city growth, a council meeting and automatic saving. Copy the new manual save to two independent clean profiles. Both must agree through the diplomatic demand. Reject tribute for capture, theft, defeat, rankings, the 432-byte hall of fame and the menu. Pay tribute for a treaty and continued play.
6. Exercise the data-disc branch with and without an opening movie. Only the movie test can be skipped when FFmpeg is unavailable.

| Private save | Bytes | Turn | Year |
| --- | ---: | ---: | ---: |
| `round.sav` | 70,019 | 1 | 4000 BC |
| `later.sav` | 70,135 | 2 | 3980 BC |
| Auto-save during the longer campaign | 70,135 | 3 | 3960 BC |
| `field.sav` | 72,113 | 100 | 2020 BC |

[The verification suite](../tests/verify.py) reads the turn and signed year at offsets 28 and 30. Test input is keyed to PeekMessage polls. `key`, `click`, `ctrl`, `shift`, `shot`, `map` and `end` are replay events. `open` and `save` supply a selected filename only at the file dialog on the private test desktop. Each process uses a clean profile. These sixteen original cases do not force saved state or invoke game routines directly.

## Campaign coverage by input

The [campaign suite](../tests/campaign.py) starts from new saves written during `--verify`. No fixture bytes, translated code, original data or private images are checked in. The tests refuse unknown seed digests before editing. Test a different edition only after revalidating the offsets, the input schedule and the expected outcome.

### Ordinary controls

Use the original application to read and write every file. The `menu GROUP INDEX` event selects a real enabled menu command on the focused frame, rejects invalid and disabled items and posts its ID as WM_COMMAND. Civilopedia opens the technology, building, wonder, military and government indexes and their articles. Further cases exercise zoom, the grid, settler movement, alliance negotiations, the tribute demand and a knowledge exchange proposal.

The editor tests use Ctrl+K and confirm through the game's own dialog. Saving and comparing this result against `later.sav` shows only the changes to file byte 15 (mask 0x80) and byte 20 (mask 0x10). A fresh launch loads the game's own editor save. These inputs count with ordinary runs. The label includes the built-in editor and does not imply an unassisted campaign. Ctrl+Shift+1 through 8 cover eight editors. The suite also opens the technology icon editor, cancels a kill trigger and creates a turn trigger with a text action. Opening a combo or list used to display empty rectangles. The event editor stalled after a list query. The port now translates the Win16 control messages to Windows combo boxes and list boxes, including the empty-selection error. Cancelling the trigger must restore the same event list.

A separate run grants technologies through the original editor, writes `modern.sav`, checks its research flags and opens the advanced unit list. The WWII run writes `wwii.sav`. The 154,571-byte result contains 396 unit records and 99 cities in this revision. Its fresh reload runs all twelve report keys, including the populated foreign advisor.

### Menu-loaded prepared saves

The test harness constructs private fixtures in memory, writes each to a fresh `game/round.sav` and selects it in the ordinary Load dialog. The replay verifies the selection and preserves the input bytes. No game code, live memory, random roll or elapsed-time result is replaced. These fixtures test the specified states. They do not demonstrate that those combinations are attainable in an unmodified campaign.

| Seed and intervention | Evidence required |
| --- | --- |
| Turn 2 `later.sav`. City record 68,128 has owner 5, coordinates (35, 47) and initial project −2. Change its signed project byte at +57 to −39 and its shield word at +28. | The city adds three shields per turn. At 196 the new save retains 199 and wonder owner −1. At 197 and 198 it records 0 and city index 4 in the Pyramids ownership word at 0x10A. The two completed wonder lists match and differ from the lower control. |
| Same city. Select projects −57 and −64 with 397 and 597 shields. | Darwin grants two consecutive advances, with both research choices. Apollo reaches the science advisor. |
| Select −36 and −37 with 157 and 317 shields. Select −35 with 77 shields in a third process. | Component and module choices are distinct. The structure case saves `frame.sav` with one structural part. |
| Start with that one-piece ship. Fill only its six count words at 0x28D2 with 39, 8, 8, 4, 4 and 4. | F12 and the Launch button produce `flight.sav`. Status at 0x28CA is 3, arrival year −3945, launch year −3960 and launch turn 4. A fresh menu reload advances until arrival, then checks the final score screens, hall of fame and return to menu. This is a synthetic space victory. |
| Turn 1 `round.sav`. Relocate the unstacked American unit at 67,766 from (35, 47) to the grassland at (58, 22) adjacent to Kyoto. Change its type to 47, 22 or 48. | Update the player map and six-byte world records together. The same first move triggers the envoy. Three spy runs must agree on the choice dialog before establishing an embassy, stealing an advance or attempting sabotage. Two more runs check city capture and trade. The caravan inherits the settler's home-city field, so the displayed income is not a normal trade benchmark. |
| Change the turn and signed year at offsets 28 and 30 to 569 and 2018 on the turn 2 seed. | The retirement notification leads to scoring, a 432-byte hall of fame and return to the main menu. |

### Timing and repeatability

The first comparison across 45 instrumented and regular runs matched all 71 save and score files. Four of 510 bitmaps differed. Three differences occupied one cell of the map and another covered the blinking end-turn label. The original asynchronous UI timers could fire at different polls. [The verification clock](../tests/timers.h) translates intervals of 165 and 550 ms for timer IDs 1 and 2 into periods of 16,500 and 55,000 message polls. This is a replay schedule, not a frame-rate estimate. The events still go through WM_TIMER and the original timer callback. The visible game, other Windows timers and the multimedia clock are unaffected. No region of a screenshot is masked. The new measurement had exactly the same gameplay address set as the initial 45-case run. Comparing `timed-coverage.log` against `timed-plain.log` under `.work/civ2/` matched all 510 screenshots, 71 save and score files and 45 input scripts byte for byte. The original executable comparison remains limited to the 13 startup and setup dialogs.

### Direct display entry

[The test-only hook](../tests/entries.h) invokes the existing guest entry `CIV2 057:005A`. The caller in local segment 35 uses a negative owner to request the automatic display. The F12 path supplies a positive owner. Run only after the prepared ship has loaded. The fixed argument is −5. Seven DLL segments put the target at global selector 64. The pinned host helper supplies a far return frame and restores the interrupted guest. Require AX=1, unchanged SS, SP, BP and DS, a nonblank display, a return to the map and the `057:1865` hit in the instrumented build.

The named `ship-preview` event needs a verification build, the test desktop and the special-run flag. A negative run without the flag stopped with replay error 36 before invoking the entry. No general jump or arbitrary memory-write command is accepted. The entire direct replay is a special bitmap. It contributes only previously unreached addresses to All tests.

### Reproducing a coverage audit

Keep the private log, run folders and matching coverage folder together. The audit validates the original hit markers, bitmaps, replay scripts, menu loads and direct-entry classification. `cases.csv` shows the number of addresses outside the earlier gameplay set and the number unique to a single case. Unique counts use all retained runs, including the direct test. A zero can be a necessary boundary control.

```powershell
$python = ".work\tools\windows-x86_64\venv\Scripts\python.exe"
& $python -m games.civ2.tests.audit_campaign .work/civ2/coverage-p0_eo3zf .work/civ2/coverage-kkx14idd .work/civ2/pinned-cov.log
& $python -m games.civ2.tests.survey .work/civ2/coverage-kkx14idd
& $python games/civ2/tests/compare_runs.py .work/civ2/pinned-cov.log .work/civ2/pinned-reg.log
& $python -m games.civ2.tests.parity .work/civ2/complete-cov.log .work/civ2/pinned-cov.log
```

### Recheck a single prepared case

After a native `--verify` build, select a `run-` ID from `cases.csv` that loaded `round.sav`. Use the matching `coverage-` folder. Both examples below come from the 142-case published-pin run. They cover the Pyramids threshold and a direct display callback. The latter deliberately stays separate from gameplay.

```powershell
$python = ".work\tools\windows-x86_64\venv\Scripts\python.exe"
& $python -m games.civ2.tests.recheck --game "D:\Games\Civ2" coverage-kkx14idd run-d33vib99
& $python -m games.civ2.tests.recheck --game "D:\Games\Civ2" coverage-kkx14idd run-dbzjetta
```

[The single-case runner](../tests/recheck.py) checks the installation, starts a private process with the retained input and compares all screenshots, saves, rankings and the event script. It does not modify either coverage set. A case built with a different clock can have different pixels. Reproduce the original time source before diagnosing a game change.

## Known limits

- No unassisted victory is claimed. Editor-assisted conquest and a synthetic spacecraft arrival test two endings. Multiplayer, long interactive campaigns, arbitrary external scenarios, every possible trigger and all alternate UI choices remain unverified. Some ship labels can show missing glyphs and the launch transition can show stale text.
- Original comparisons cover setup dialogs only. Confirm interactive file selection, non-default DPI, other fonts, audible output and the original loader before expanding the claim.
- Of 260 static imports, 254 have handwritten handlers in the pinned host or this adapter. The remaining entries include the absolute `__AHSHIFT` import, DrawIcon and four ToolHelp diagnostics. None of the ordinary runs triggered a default handler. The port handles startup floating-point services but does not deliver a full Win87 exception callback. Test interactive file selection and editing, additional fonts and display scaling.
- Windows Arm64 has a cross-build only. [Other desktop and packaged targets](../../../docs/packaged-platforms.md) still need a portable Win16 window, graphics, media and storage backend. The portable PE32 fixture tests a separate path.

## pcrecomp reuse review

The pre-extraction baseline uses `a21419f672449b719a658c2edcc6c2bac198eaab`. The logs `complete-cov.log` and `complete-reg.log` record 142 runs each. All 1,349 frames, 222 saves and score files, event substitutions and input scripts matched byte for byte.

### Ownership after review

The DLL-first setup still uses `ne_link` and `RecompGame`, as in the Win16 family that includes Catz and CivNet. Comparing the generator, dispatch, CPU helpers, direct-call boundaries and the related host implementations identified no new instruction, stack rule, generic switch pattern, emitted C rewrite or entry seed. The candidate changes are confined to the Win16 host and a synthetic test.

| Owner | Decision and evidence |
| --- | --- |
| Official base | Reuse the upstream WinG object disposal and bitmap orientation, DrawText handling and USER services. Eliminate overlapping local implementations. The clean pre-extraction runs exercise the resulting host. |
| Windows fork | Reserve the guest palette range, recycle deleted slots, honor the declared color count and implement nearest-index lookup. Preserve the window owning a redirected screen DC. Marshal signed rectangles and optional clip areas for UnionRect and ScrollWindow. Add an opt-in `custom_controls` field so a port can own derived controls without intercepting GetClassInfoA. |
| Windows Ports | The launcher, private copies, test desktops, address reports, pin validation, replay checks and source-only packaging apply across ports. |
| Civ2 | The two Borland relocation tables require exact fixup checks in [link.py](../link.py). Moving them to the NE decoder would risk treating a different program's code pointers as data. Class names, control messages and procedures, disc layout, paths, codec and clock policy, saves, editor commands and special entry remain local. |

The game-free `tools/ne/win16_host_test.c` exercises the fork headers without a game. It cycles a slot 1,024 times with adjacent palettes occupied, covers table exhaustion and invalid handles, tests color ties and padding, and checks aliased and empty rectangles, null pointers, negative movement, four clipping combinations, screen and redirected DC ownership, and PASCAL cleanup sizes. The synthetic NE code map runs separately. Six optional comparisons with other local binaries and IDA exports were skipped because the required pairs were unavailable. No other Win16 game was used to validate the extraction.

### Handoff to the fork

The first commit on [`soarqin/pcrecomp:win-recomp`](https://github.com/soarqin/pcrecomp/tree/win-recomp) after the official tip is [`c67cc094fe8264dc22783282f63ca9be243ff34b`](https://github.com/soarqin/pcrecomp/commit/c67cc094fe8264dc22783282f63ca9be243ff34b). Its sole parent is `a21419f672449b719a658c2edcc6c2bac198eaab`. The branch was created directly from the official commit without using fork main or the DOS branch. Its six changed files contain only host code and the game-free test. The published tree matched the tested tree `9e92bb55bbb6167cd4c4e8e453b523fe890df167`. An independent checkout through `cmake/checkout.py` resolved that commit and passed the Windows host test before the pin changed.

[The handoff comparison](../../../docs/adding-a-game.md#compare-a-civ2-handoff) checks both `candidate-cov.log` and `pinned-cov.log` against `complete-cov.log`. The 37,141 keys stayed in the same order. All 142 replays matched on category, input and the complete hit bitmap. All 1,349 frames and 222 save and score files agreed. The six segments contributed 9,092 instruction comparisons, with zero disagreements. The published pin passed 33 project tests, the synthetic NE code map and the Win16 host regression. The synthetic Win32 PE entry and stack fixture passed 40/40 cases and the separate instruction suite passed 470/470. These checks do not add gameplay hits.

In each phase the regular `--verify` run also matched its own instrumented counterpart on every frame, script and save or score file. The pairs are `complete-cov.log` and `complete-reg.log`, `candidate-cov.log` and `candidate-reg.log`, and `pinned-cov.log` and `pinned-reg.log`. All six runs include the original intro check. The two individual recheck commands above matched ten and eight frames respectively on the pinned build. These repeat runs confirm the same 142 cases and contribute no extra entries.
