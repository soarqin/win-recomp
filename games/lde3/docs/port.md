# LDE3 port notes

[Game README](../README.md) · [Changes](../CHANGELOG.md) · [Windows Ports](../../../README.md)

## Revision and execution

The supported `lde3.exe` is the GBK 1.0.5 localization of 1.0.8.3, 2,498,560 bytes, SHA-256 `bb6a9271d13432b5eaafc7492f3e87f7947b68c467b3c46b78fb28ad296a3b7b`. The PE32 image has base 0x400000, CRT entry 0x585B90, language 2052, 465 IAT slots and no TLS, relocation or delay-import directory. Only the EXE is translated. Keep the executable, PE data image, translated sources, profile, saves and evidence private. The checked input must match before the generator applies any offsets.

The first target is `x86-windows-msvc` on Windows 11 x64 (10.0.26300), Visual Studio 2022, SDK 10.0.26100, system ACP 936. The pinned native32 bridge needs MSVC x86. The launcher reserves the image and starts the guest on a worker with a larger stack. The bridge maps the private PE data and resources, disables execution of guest text, binds imports, and sends callbacks through the compiled dispatch table. It does not start the original EXE. The only observed stack-generated function is the MMX probe in 0x5090D0. At 0x509110 and 0x509118 the guest calls its four-byte stack buffer. The host checks the buffer and calls the pinned CPUID helper for the two leaves. It never executes the stack buffer.

The normal output is `.work/lde3/win-amd64/x86-windows-msvc/release/bin/`. The game changes to its own directory before any guest code. Run the private layout described in the [README](../README.md). Use a writable directory. A missing startup background previously led to a fault after the first failed open. The launcher now checks that background, the memory image and the system scenario directory first, and reports a missing local path. Other missing files still fail through the ordinary file APIs.

## Local media

A read-only survey of the supplied MODE1/2352 BIN found one data track, no CD audio tracks and a Joliet file tree. All 1,685 disc paths in `LDE3/res`, 308 in `LDE3/scenario` and 109 in `LDE3/web` exist on disk. Of those, 1,526, 170 and 100 respectively were byte-identical. Use the installed localized files. All 282 help files matched. The only absent paths in the disc's LDE3 tree were `hlp/Thumbs.db` and `_lde3.ini`, a byte-identical duplicate of the disc's `lde3.ini`. The builder stages the installed resources, scenarios, help and, when present, the ending templates and their graphics. It skips the disc, installers, earlier reports, tools, configuration, DLLs and saves.

- 0x553670 enumerates logical drives, selects type 5 and calls 0x553410. At 0x5533DE skip both arguments and the call into this scan, retaining the existing return value at 0x5533F6. At 0x5533FB go directly to the original epilogue at 0x553404 without copying a drive letter.
- 0x553D60 calls the cached-drive check at 0x553640, then unconditionally goes to 0x553DE7 on this edition. At 0x553D63 take that same finish without querying any drive.
- 0x506A40 has a version-specific path to a disc-side EDP3 DLL. At 0x506A63 take the existing local finish at 0x506BF3. The [generator](../generate.py) checks original bytes at every source and destination. No virtual drive or successful dummy file open is provided.

## Profiles and saves

The registry imports use the native32 file backend. The local `lde3.cfg` declares all four supported roots, including classes for the attempted file association. Missing roots cause a startup failure. The private install name is relative. Game profile calls go to the absolute path of the adjacent `lde3.ini`. Keep the profile private, as it contains the offline ID. Do not import online credentials. The player does not read the Windows installation keys.

Resources 0x801E, 0x8025 and 0x8026 name the world and two backups. File opens, status queries, directory operations, deletion and rename map the guest's `usr` tree to `saves`. Paths outside the local root and linked paths are refused. The original uses a file status record at 0x5119C0 and checks it during 0x511DE0. Windows gives a copied file a different creation time. For worlds, the adapter uses last-write time for both guest timestamps so that copying the profile and saves together with modification times preserved works across directories. No world payload is edited.

### Importing an existing world

Use a separate player directory with your own local profile, with the game closed and no saves in that directory. Back up the source files first. From the repository root run

```powershell
.work\tools\windows-x86_64\venv\Scripts\python.exe -m games.lde3.import_save --game "D:\Games\LDE3" --dest "D:\Private\LDE3Port"
```

The importer copies the primary world and available rolling backups, creates the corresponding local file status record, and refuses a nonempty save directory. It does not merge worlds or transfer accounts, exchange files or web pages. The game's normal launch restores a valid primary world automatically. Exiting with confirmation writes a new world, rotates the previous primary to `lde3s.bak` and moves the earlier backup to `lde3s.bk2`.

## Optional services

The offline ID prompt distinguishes local play from network registration. 0x4D92xx and 0x52A1xx read FTP server, login and upload settings. The call at 0x51DE40 in 0x51DD60 reads the server mode. The card path around 0x47E70F loads CoCard and looks up StartCardBattle. The separate JPEG helper at 0x5041E0 loads jltijg. The player permits only selected Windows libraries on dynamic loads. It declines external browser and updater launches, WinINet sessions, socket creation and host-name resolution. Neither bundled DLL is loaded. No network was needed for the measured world, party or save paths. The game wrote two local retirement pages under `web/Ending/Output` from its installed templates. Only `web/Temp` and that output tree accept writes under `web`. The separate homepage, online exchanges, card battles, publishing and browser launches are unsupported. The survey cannot rule out later optional events requiring the original helpers.

## Coverage

**Complete.** Windows 11 x64, MSVC x86, GBK 1.0.5 (1.0.8.3), pcrecomp `c67cc094fe8264dc22783282f63ca9be243ff34b`. The single-module measurement counts dispatchable guest entries. All tests measures the union of entry keys. It does not imply every branch, quest, encounter or possible input was played.

| Verification | Entries | Result |
| --- | ---: | --- |
| First launch | 910 | Local offline registration prompt |
| New world | 2,578 | Character creation, two writes, clean exit |
| Resume | 2,033 | Same character and both backups after cancel and confirm |
| Imported party | 2,234 | Town, commission, settings, inn, plaza |
| Town from Load | 2,077 | Frame close and cancel, web handler and shell suppression |
| Purchases | 2,260 | Successful purchase, insufficient funds, exit |
| Purchase from Load | 2,188 | Restored balance and party |
| Plaza combat | 2,301 | Attack, cancel flight and end without overwriting the save |
| Dungeon | 2,275 | Travel, move, search, save |
| Dungeon from Load | 2,119 | Restored status and further movement |
| Retirement | 2,140 | Two ending pages, reset, retained backup |
| Gameplay union | 3,299 / 23,854 | 13.83%, 11 ordinary replays |
| Prepared and special | 0 | No edited saves or direct entries |
| Independent comparisons | 23,854 | 15,964 bodies and 7,890 aliases dispatched separately |
| All tests | 23,854 / 23,854 | 100%, zero exclusions, zero untested keys |

### Discovery

The reports count entries in one EXE. The initial 23,804-entry build reached 1,850 entries during startup and world generation. Shutdown exposed six missing CRT callbacks. At 0x4039C0, 0x403BC0, 0x403DC0, 0x403FC0, 0x4041C0 and 0x524410 the program pushes a callback address and calls the registration routine. Each callback begins 16 bytes later and destroys an array of strings. The revised inventory includes all six, reached on normal teardown through 0x588555.

The first four removed discovery candidates are mid-instruction bytes. 0x498D00 is inside the load at 0x498CFE. 0x498D03 and 0x498D04 lie inside the load at 0x498D02. Their apparent pointers straddle index tables or return immediates and the padding sequence 8D 49 00. 0x5289D2 is the displacement of the short branch at 0x5289D1. The latter two misdecodes yielded INS and INTO at 0x498D07 and 0x5289E4. None is a real transfer target. No dead-code exclusions are applied.

Two further false starts were verified by inspecting instruction boundaries, data and incoming transfers. Rebuilding removed exactly 0x440742 and 0x58FFFF, leaving 23,808 entries. There are no dead-code exclusions.

- 0x440742 is index 10 of the 25-byte switch map read at 0x4406B8 after a bound check against 24. The actual destinations selected at 0x4406BE are 0x440674 and 0x440679. The apparent E9 at 0x440663 is the ModR/M byte in `81 E9 DA 00 00 00` starting at 0x440662. No other relative or absolute reference leads to that data byte. The next true body at 0x440760 now owns its labels.
- 0x58FFFF is the displacement of `DC 7C 24 08` at 0x58FFFC, the branch target at 0x58FFC7. Its only apparent pointer is the unaligned dword at 0x614A9E. That crosses two consecutive table fields, the last two bytes of -1 and the first two of 0x58, in repeated triples of values and offsets. No relative branch or aligned pointer targets this displacement.

### Changes to the inventory

The earlier survey reached 2,815/23,810 during play and 23,054/23,810 in the union. After the two discovery corrections and additional inputs, ten fresh runs reached 3,307/23,808 (13.89%) and all 23,808 independent comparisons passed. A subsequent command-table check reopened coverage. The earlier bitmaps belong to their own inventories.

- The MFC command for the website has ID 40009. The record at 0x5D2F10 points to 0x507170, immediately following two destinations and a byte map at 0x507160 and 0x507168. The strict log reported an unresolved indirect call from 0x596C5C. As at 0x507180 and 0x507190, the function pushes a string, calls 0x579840, removes the argument and returns. Registering the actual function lets the normal shell restriction handle this action. Checking aligned message records in read-only data for a message, ID range, signature and code pointer found this one missing candidate.
- In 15 scope records at 0x5E3E78 through 0x5E4548 the handler after the filter starts with `mov esp,[ebp-0x18]`. In 30 unwind records at 0x5E6BD4 through 0x5FA798 the function pushes a destructor, element count, stride and array address, then calls 0x583E02. The [generator](../generate.py) names each entry. The new inventory adds exactly these 45 functions and the one web handler. All previous keys remain. No old bitmap was imported into this measurement.

### Reproducing the survey

Use `--test` for first launch. The full survey requires a private, normally closed offline profile in `.work/lde3/offline.cfg`, the original primary matching the hash in [verify.py](../tests/verify.py) and the installed ending templates. The guest allows a single instance. Keep the replays sequential. The audit rejects a shorter run, including a verification performed without the private inputs. Use the coverage directory printed in the log in place of `coverage-ID`.

```powershell
.\build.cmd --self-test
.\build.cmd lde3 --game "D:\Games\LDE3" --test
.\build.cmd lde3 --game "D:\Games\LDE3" --verify --coverage *> .work/lde3-cov.log
.\build.cmd lde3 --game "D:\Games\LDE3" --verify *> .work/lde3-reg.log
.work\tools\windows-x86_64\venv\Scripts\python.exe -m games.lde3.tests.audit .work/lde3/coverage-ID .work/lde3-cov.log .work/lde3-reg.log
```

### Entry comparisons

[Entry checks](../tests/entries.py) rebuild the patched PE from the hash-checked input and require byte equality with the lifted image. The independent reference maps the PE and uses the 465 IAT slot addresses as external boundaries. The compiled probe dispatches every key, including each alias, to the first call, transfer out of the body, return or checked trap. It compares the entry and owner, destination, general registers, defined flags, stack, written pages, floating-point stack and control word. Calls check the pushed return address against the next x86 instruction before translating the lift's sentinel. Keep the complete input ledger, mapped reference, compiled probe and per-entry result digests. The six 40-case whole-function differential checks give no additional entry credit.

- The [fixture table](../tests/fixtures.tsv) supplies 860 entries needing explicit inputs. The other entries use deterministic integer templates. Bitmap loops need distinct small counts, strides and mapped pointers. Ten MMX cases compare all eight registers after EMMS. The x87 cases include depth eight, two rotated initial stacks and five explicit nonfinite results, checked by representation with invalid operations and stack faults rejected for those results.
- For the 16 explicit software interrupts at 0x58F9BA through 0x58FDE1 the verifier checks the stack adjustment and reaches the exact INT 6 address before exception delivery. The compiled trap hook must report the same address and 0xC0000005. No fault, timeout or unexecuted entry receives credit. At 0x509110 a stack transfer must address the verified CPUID buffer. At 0x5214AF the indexed jump belongs to the block after 0x5214A9 even though the emitted expression has no separate address comment.
- Earlier probes found an AF mismatch after 0x4396AE and an OF mismatch after 0x58F353. The first depended on the reference write hook across REP STOSD after a comparison. The second used a multi-bit shift with undefined OF. The retained inputs take the checked call path with EBP 2001 and a defined one-bit shift respectively. Neither comparison masks an additional flag. These tests establish matching execution for the recorded inputs only.

### Save survey

- [The replay driver](../src/replay.c) delivers synthetic Win32 messages on a private desktop. It waits for controls during world creation and uses the game's keyboard navigation, menus, list selections and mouse handlers. World and map transitions write through the guest serializer. No case patches a live party, edits a serialized world, forces an event result or invokes a game function directly.
- A new world writes first at creation and again on exit. A fresh process automatically loads it and can cancel the first exit request, then confirm the next. The test matches the named character windows and checks both generations of backup. The supplied world has four party members and a 929,165-byte primary. The town route opens commissions, settings, the inn and the plaza.
- For an explicit load, the runner starts with the intended primary parked outside `saves`. It dismisses the title prompt and makes the unchanged file available. It asks the frame to initialize the File menu and checks that Load (57601) is enabled before sending the command. The log must show a successful primary open after the menu marker and none before. Three independent cases select the supplied town, a new purchase and the saved dungeon. Every reload must preserve its own roster.
- In the shop, selecting the first item and buying it spends 67 G from 1,833 G. An attempted 5,007 G purchase at the temple leaves 1,766 G. The game must show 1,766 G again after a fresh menu load. An earlier control with no list selection left the original balance unchanged. The test varies the price via the game. The supplied save has no verified editable balance offset.
- Entry into the dungeon writes a transition save. The party moves north, searches and exits. The separate dungeon load must reopen the dungeon tiles and allow movement in two directions. The first and second backups must then match the preceding primary and first backup byte for byte.
- The plaza route selects the first opponent, confirms an attack, enters the battle scene, cancels the retreat prompt and issues an attack. Exiting combat accepts the game's forced-end prompt. That path must retain the pre-battle primary without a write. The retirement route uses a separate disposable world. It reaches ED_01 and EO_01, writes both local reports, declines to continue with another character and confirms the reset. The primary disappears and the original backup survives.
- Except for the explicit first-run smoke endpoint, every script reaches a normal guest exit without a scripted end. For this edition the sequence is WM_QUIT 0, frame destroyed and ExitProcess 1. The logs must include the final player action. Negative startup separately checks that a missing local background fails with status 2. A concurrent launch previously hit the original single-instance warning. All accepted replays have separate working directories and run sequentially.

### Window checks

A separate disposable run of the ordinary player exercised the native MFC frame and MDI client. At (110,95) and (-22,50) the title, client, four edges and four corners returned the same native hit-test codes (2, 1, 10, 11, 12, 15, 13, 14, 16 and 17). Resizing through 1460×910, 1440×890, 320×240 and a requested 3810×1650 produced a maximum of 3460×1460 on this desktop. Restoring 1450×900 succeeded. Activating overlapping scene and map children in turn at client point (130,99) returned 65280, 65281 and 65280 by hit testing before the clicks. Both Settings and Exit disabled the owner. Escape and cancelling the first exit returned control, and confirmation saved the world.

These are native message and placement checks. Physical dragging, prolonged resize stress, hardware input, other display scales, non-936 systems and complete sound playback remain untested. The measured scripts mute sound and movies. No mobile, Web or non-Windows host is included. Such targets would need persistent storage for the profile, save timestamps and backups.

### Remaining gameplay groups

The following partition of the 20,555 comparison-only addresses uses the ordered inventory, the OR of the eleven hit bitmaps and the owner column of `probes.tsv`. Apply the rows in order. All of these entries remain eligible.

| Count | Group | Preconditions and evidence |
| ---: | --- | --- |
| 7,704 | 0x5AF7B0 through 0x5C5D98 | This region contains exception handlers and cleanup functions. At 0x5BE4F8 the handler registered by the battle command loads its exception data and jumps to 0x5833BD. The attack and both exit paths succeeded without throwing. 0x5AFDCE destroys an array on unwind. Deliberately corrupting an object or failing an allocation would leave ordinary play. |
| 2,627 | Aliases whose owner ran | Examples include 0x401047 in 0x401000 and 0x51C538 in 0x51BEF0. Normal town commands enter the owner. Reaching an internal label by fallthrough gives no separate dispatch hit. The two aliases actually dispatched by gameplay were 0x59770A and 0x59EF36. |
| 5,261 | Other aliases | 0x401861 belongs to 0x401810. 0x490997 belongs to 0x490880. Neither a character save nor the menu can request a given machine-level continuation. Each comparison explicitly entered the alias. |
| 1,073 | Remaining bodies at or above 0x580000 | Includes CRT arithmetic, MFC and exceptional paths. Examples include 0x58AFBB for a nonfinite result and 0x58F9BA for a software interrupt. New world creation, movement, loading and both shutdown outcomes gave no natural way to request those boundary conditions. |
| 122 | Remaining 0x49xxxx bodies | Pixel and rectangle variants such as 0x490880 and 0x492F30 need particular source, destination and stride combinations. Town, dungeon, combat, ending and resized displays exercised drawing. The measured replays reached 80 entries in this range. Synthetic buffers supplied other contracts independently of the desktop. |
| 3,768 | Other application bodies below 0x580000 | Includes local error recovery (0x4010C1), the disabled drive path (0x553670 and 0x553410), external components (0x47E6E0 and 0x5041E0), update (0x507080), other state-dependent menus, scripts and world events. The missing-background case stops before the guest. Enabling external services, a drive or the original optional DLLs would change the offline environment. The menu table and state checks below explain the remaining survey boundary. |

The command groups at 0x51B9B0, 0x51BEF0, 0x51C820 and 0x51C9F0 cover party, town, dungeon and battle actions. The guards at 0x51BF2B and 0x51CA6D require different modes, 3 and 5. A town command alone cannot create a particular encounter. Trials included a new randomized world, the installed party, other facilities, the travel selector, multiple attack timings, the dungeon transition and retirement. The same primary must be paired with its own status record. No supplied independent late-game world or verified writable field for event selection, age, disease, enemy AI or RNG was identified. Repeating the same town save cannot select an exact rare script or an old-age ending. This open-ended game has a voluntary retirement path. The survey demonstrates that ending, without claiming a decisive battle victory, death or every character ending. A future save immediately before a distinct event would warrant another gameplay batch.

The measured world, purchase and dungeon primaries were 932,633, 929,053 and 966,080 bytes. The three subsequent saves retained these as their respective first backups. The dungeon load showed the same floor, light and clock, then advanced after movement. The [paired audit](../tests/audit.py) compares those status pixels and the balance panel, plus commands, roster, file rotation, entry ledgers, reference images, masks and hit traces. All raw receipts stay in the private work tree.

### Repeatability and retained evidence

Both verification commands passed. The 23,854 input rows, reference image and compiled comparison reports agreed byte for byte. They cover 12,116 call boundaries, 7,639 jumps, 4,083 returns and 16 interrupt boundaries. All 11 scripts had matching event sequences with and without counters. The launch smoke check, 56 game-free tests, 470 instruction comparisons and six additional 40-case samples also passed. No accepted run reached 0x553670, reported a missing dispatch or requested a socket or WinINet session.

On the private desktop, 27 of 34 PrintWindow captures were byte-identical. The new-world creation and resume images differed across the independently generated worlds. The last shopping frame differed in a strip of the town scene at x=83–627, y=156–214. Three battle frames varied. The enemy information panel showed question marks in one replay and bars in the other. The first battle frame also differed inside the scene. The attack, retreat cancellation, forced exit and unchanged pre-battle world matched. These observations establish repeatable actions and save outcomes. They do not establish deterministic RNG or identical battle information on every run.

The host's private `.work/lde3/complete.md` links the two builds' reports, input files, logs, saves and comparison results. `complete-sha256.tsv` records the accepted artifacts. Keep them with the ordered inventory, scripts and bitmaps. If the input, dispatch inventory, execution path or required evidence changes, repeat the survey and revisit the status.

## Toolchain review

[Review complete](reuse.md). Keep the current Windows fork revision. The direct lift matched all 61 generated C files and all 23,854 dispatch keys. The review records the distinction between compiler-generated cleanup functions and parent-frame resume aliases.
