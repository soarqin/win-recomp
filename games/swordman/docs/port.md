# Swordman port notes

[Game README](../README.md) · [Changes](../CHANGELOG.md) · [Windows Ports](../../../README.md)

## Input and translation

The supported Taiwanese executable identifies itself as Dynasty Inc. Swordman 1.0.0.1. The title shows V1.0. Its SHA-256 is `2ad46144eaca95b92a7d28ad946687df09fb0c3155cf3ccafa8381fba53afbb2` (446,464 bytes). Both the digest and i386 PE32 format must match before applying either change. No update installer runs. Re-check the digest after any update.

The single image loads at 0x400000, enters the CRT at 0x451F70 and calls WinMain at 0x450180. It has code, read-only data, initialized data and zero-fill, icon and version resources, 136 imports, no delay imports, TLS directory or base relocations. The private image supplies the initialized sections and guest IAT values. No original instruction bytes execute. The port starts at the lifted CRT, dispatches address-taken code through the static table and runs callbacks on one guest stack. There are no extra seeds. Bink and Miles are service interfaces. The port never loads the installation's binkw32.dll, mss32.dll or MP3DEC.ASI. The optional fullscreen DirectDraw and DirectSound paths are outside the supported windowed mode. An unsupported import or dispatch stops the program.

### Local files without CD 2

In the original directory mode, 0x412B00 first checks the installation root. Then 0x4129D0 scans drive types, asks for a volume labelled SWORDMAN_2 and constructs a drive-based SWORDMAN path. The separate 0x412860 resolver keeps an existing local name or searches a table to form another path. This installation already has the data locally.

[The generator](../generate.py) verifies both instruction patterns on a private byte array, then changes two branches before discovery and lifting.

- At 0x412B67 jump to 0x412B75 after the local directory check. The original routine still sets its ready flag and unwinds the stack.
- At 0x412881 always take the original copy-local-name branch to 0x412993. An absent resource fails locally. Neither a fake drive nor a fake successful file open is provided.

The original EXE and ISO are unchanged. The builder and player do not need the ISO. The temporary PE used for discovery is discarded after lifting. Do not reuse these addresses with another revision.

## Running

Keep `SwordmanPort.exe`, `mem_image.bin` and `NOTICES.txt` together. The normal output is `.work/swordman/win-amd64/x86_64-windows-gnu/release/bin/`. Place a private `game` folder beside them with these data directories, or use the local layout produced by the following commands from the root.

```powershell
.\build.cmd swordman --game "D:\Games\Swordman" --package-assets
```

The command prints a fresh private assets directory. Copy the three output files into that directory and start `SwordmanPort.exe` there. The game looks beside the executable if there is no `game` subdirectory. Copy desired saves separately. Back up saves before use.

| Files | Purpose |
| --- | --- |
| Camp, Face, Magic, Misc, Rpg, Shop, Sprite, Stage | Required local graphics, Traditional Chinese font, maps, text and scripts |
| Movie, Music | Bink files with .mov names and MP3 streams |
| GD00.GSF through GD04.GSF | Optional camp records |
| GAMEDATA.GCF | Optional battle resume |
| SWORDMAN.LOG | Diagnostic output written by the game |

The guest sees `C:\SWORDMAN\Sm_win2.exe` regardless of the physical folder. The host maps that prefix to the data directory and accepts only the save and log filenames for writing. Use a trusted local copy without links. The host treats the game's ANSI text as Big5 (CP950). It presents the original 320×200 16-bit DIB in a resizable 640×400 window. The guest polls virtual keys and receives key transitions through its window procedure at 0x450450. Its multimedia timer callback at 0x44F6B0 posts WM_USER every 40 ms. Replays advance that timer without wall-clock sleeps.

The title requires the local movies. Set `WINPORT_FFMPEG` to a full executable path if FFmpeg is outside PATH. The adapter uses FFmpeg pipes for 320×200 Bink video and PCM, waveOut for sound effects and movie audio, and Windows MCI for MP3 streams. `WINPORT_NO_AUDIO=1` disables audio output. Tests run muted. If the window stays black, check FFmpeg and the original Movie directory, then read SWORDMAN.LOG for missing files. The original CRT's log timestamps use legacy year and month fields. Use the replay tick to locate an event.

## Coverage

[Coverage status](coverage.md) is **Complete** for the Windows x64 windowed game. Gameplay reached **1,339 / 3,734 entries (35.86%)**. All tests reached **3,734 / 3,734 (100%)** with no exclusions. The [verification script](../tests/verify.py) recognizes five camp saves and one battle file by SHA-256. The [campaign survey](../tests/survey.py) derives further inputs from newly written records. A smoke test needs no saves. A full audit requires all matching inputs and two successful verification logs. See [reproduction](coverage.md#reproduction).

The inventory contains 1,808 bodies and 1,926 dispatchable aliases. Coverage records the address requested on entry. Jumping to a label inside a body does not dispatch its alias. The denominator is fixed at 3,734. Static disassembly of 95.2% of the code range measures a different quantity.

### Survey history

Each row is one retained measurement under the private Swordman work directory. The two columns of hit counts show ordinary runs first, then additional entries reached through prepared saves. Combined and Coverage refer to gameplay. Through `coverage-i2bmyida`, All tests equaled gameplay because the four compared functions already ran during play. In `coverage-joebjah9` the [entry comparisons](coverage.md#compiled-entry-comparisons) added 2,395 new addresses. There were no special entries or exclusions.

| Measurement | Runs | Ordinary | Added by prepared saves | Combined | Coverage | Main additions |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| coverage-z3kb8xm6 | 12 | 785 | 0 | 785 | 21.02% | New game, camp save and restore, battle orders |
| coverage-or4haem6 | 19 | 985 | 0 | 985 | 26.38% | Depart camp, resume a battle and switch turns |
| coverage-acczx8zl | 68 | 993 | 228 | 1,221 | 32.70% | Towns, combat, victory, defeat, stages 00–35 |
| coverage-btmvmgye | 89 | 1,135 | 148 | 1,283 | 34.36% | Normal battle loss, skills, alternate ending and bonus victory |
| coverage-95m2xmkc | 96 | 1,157 | 154 | 1,311 | 35.11% | Forging, item transfers, objectives, reload and sound controls |
| coverage-s5hn68ts | 105 | 1,157 | 176 | 1,333 | 35.70% | Treasure, medicine, targeting and item movie |
| coverage-i2bmyida | 106 | 1,157 | 182 | 1,339 | 35.86% | RPG07 first visit and extended turns in stages 11, 16 and 19 |
| coverage-joebjah9 | 106 | 1,157 | 182 | 1,339 | 35.86% | Same replays plus all 3,734 compiled entries tested separately |

Five camp slot loads select scripts 33, 29, 30, 31 and 33 respectively. GD04 has different header values from GD00 despite sharing its campsite. Each party saves to GD00 and then loads from that single new file in a separate process. The departures load stages 34, 30, 31, 32 and 33. The game also rewrites the 56,458-byte stage 35 battle file. A fresh process checks the restored camera, unit information (F1) and map (F2).

The four additional differential checks on functions at 0x44D400, 0x44F760, 0x44F7A0 and 0x44F7B0 cover queue reset, the timer latch and audio settings. They matched 40/40 cases each with seed 1. The asset-free self-test passed 36 unit tests, the pinned NE and PE checks and 470 instruction comparisons. A clean smoke build reached the opening dialogue.

### Desktop and limitations

A separate muted desktop check played the opening to the title, tapped Enter and compared the 640×400 client with the 320×200 replay at 5 bits per channel. All sampled pixels agreed. A held arrow with Shift changed the selection. The window survived focus loss and return, two clicks, a drag, resizing to 800×500 and normal close. The game has keyboard controls. No mouse action was assigned. Wait for the title transition to settle before selecting a command. An input on the first matching transition frame can be ignored.

The Windows host imports system and CRT libraries only. The original CRT includes dynamic lookups for USER32 dialog helpers and IsProcessorFeaturePresent. The tested paths do not require a guest DLL loader. The CRT's exceptional paths, guest exception unwinding, fullscreen DirectDraw and DirectSound, audible playback, original-to-port screenshot parity and other hosts remain outside this survey. Only compatibility in the direction from original saves to the port was tested. No player installation or registry settings were changed.

## Toolchain review

**Keep the current [Windows fork pin](../../../cmake/pcrecomp.rev).** The review was repeated after reaching 100% All tests and retaining the [paired baseline](coverage.md#result-and-evidence). The checkout was clean on `soarqin/pcrecomp:win-recomp` at `c67cc094fe8264dc22783282f63ca9be243ff34b`. No additional pcrecomp rule or fork change was needed.

The comparison with `coverage-i2bmyida` found an unchanged game generator, host, dispatch table, CPU interface and seed list. The fresh direct lift reproduced the previous review hashes. The new [entry verifier](../tests/paths.py) uses the pinned trace hook in a test executable. The pinned `difftest.py` extracts multiline function bodies for independent samples. The one-line alias stubs share their owners' code, so this port also enters them through the actual linked table. Keep the synthetic register and memory fixtures, stack-probe return case and exact IAT checks in Swordman. The DOS Ports flat checker also compares compiled code against Unicorn, but its dispatch unit is a DOS block. Windows Ports owns the common union report, missing-entry list and completion rules.

### Check against the pinned lifter

Starting from the checked original, the review reapplied the two private media changes and called `tools/lift/drive32.py::lift_image` directly with the saved catalog and an empty seed list. All ten C chunks and `recomp_part.c` matched the retained files byte for byte. The returned entry list, the single-image dispatch table and `blocks.txt` agreed in order at all 3,734 addresses. There were 1,808 bodies, 1,926 aliases, ten catch records, no extra targets outside the catalog, no missing terminators, no lift errors and no unimplemented instructions. The private `retained/review.log` records the hashes.

| Candidate | Evidence and owner |
| --- | --- |
| Instruction helpers, switches and seeds | The stock lifter already handles the stage and town jump tables, splits, alias stubs and local dispatch. The host uses `runtime/recomp32/recomp_types.h` for based memory, register transfers, flags, x87 operations and calls. Swordman adds no instruction helpers, emitted body edits, manual function overrides or entry seeds. Keep these mechanisms in pcrecomp. |
| Entry table and coverage | `lift_image` returns sorted VAs and emits a table for separately linked parts. [Windows Ports](../../../common/translate32.py) supplies the single-image table, entry wrapper and first-hit report. In `tools/lift/generate.py` the alias stub sets `g_alias_entry` before the owner's `RECOMP_ENTER` and the owner clears it on the way to its local label. Record that requested VA in the reporting hook. The dispatch logic stays unchanged. |
| Host lookup and stack | The pinned `runtime/recomp32/main.c` and `runtime/win32hle/host_lite.c` already search sorted dispatch tables inside their respective hosts. The [Swordman host](../src/host.c) supplies the same lookup contract with an empty manual table. Its four-argument window and five-argument timer callbacks push `RECOMP_RETADDR` and require exact ESP restoration. It checks frame push/pop order only. No general exception unwinder or new stack convention was inferred. |
| Memory and imports | `native32` uses an MSVC x86 host with flat memory. The 64-bit `win32hle` path supports based memory, a shim registry and `hle_call_guest` with register snapshots and machine locking. This port uses one guest stack, a reserved 4 GiB mapping and 136 self-addressed IAT slots. Keep the specific memory layout, slot ordering, stdcall argument counts and failure checks with Swordman. |
| Window, media and files | The pinned `win32hle/bink.c` uses a 32-bit Bink buffer and a mixer. Its `mss.c` provides the RIB/ASI interface used by Civilization III. Swordman expects a 16-bit buffer with pitch 640, Miles sample and stream calls, a 40 ms timer and a specific message sequence. The DIB, FFmpeg pipes, waveOut/MCI adapters, CP950 mapping, local paths, dialog guards, save fields and media patches remain in this port. |

Of the 136 imports, 24 have no standalone switch case. These include the two bypassed drive queries, unused ANSI or CRT alternatives, dynamic loading, error handling, cursor and fullscreen services, and three Bink symbols. `BinkOpenMiles` is passed as an identifier to `BinkSetSoundSystem`. The accepted runs needed no unsupported call. A new call or unresolved indirect target should fail and trigger investigation.

### Related ports and regression

[Civ2](../../civ2/docs/port.md#pcrecomp-reuse-review) uses a DLL-first NE link, segmented addresses, PASCAL cleanup and the Win16 host. The two games share builder, replay and coverage policy. Neither Civ2's relocation checks nor its callbacks provide a second use for the Swordman IAT and stack layout.

The [game-free PE32 fixture](../../../common/tests/pe_host.c) exercises the same generator and reporting hook. It seeds just the fixture's second instruction, enters it twice with EAX = 5 and then calls the full function with stack argument 11. Both versions produced 38 then 80 and restored ESP. The tracer from `cac2a76` reported only 0x401000. The corrected tracer reports 0x401004 once, followed by 0x401000 once. The full body also passed 40 differential cases. See `trace_control.log` and `alias-test.log` under the earlier `coverage-i2bmyida/retained/` and the current `coverage-joebjah9/retained/self-test.log`. Fixture hits are outside the game survey. Revisit shared host code if another PE32 port needs the same callback and import contract.
