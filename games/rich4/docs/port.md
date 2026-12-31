# Rich4 port notes

[Game README](../README.md) · [Changes](../CHANGELOG.md) · [Windows Ports](../../../README.md)

## Revision

The Traditional Chinese title shows V3.11. The only supported executable is the
602,112-byte Watcom i386 PE32 rich4.exe with SHA-256
`5a90aee28ee5f7a5c3ba5cb935c9e55751a529c25fcd91208748a66293569550`.
It runs at 0x400000. Execution starts at the lifted CRT at 0x45709C,
which calls WinMain at 0x401B9C. There is one image and no delay imports
or TLS directory. Use CP950. There is no update step.

### Private image and files

The builder checks the digest and machine type before interpreting offsets.
The image contains AUTO code, the import table, DGROUP, zero-filled BSS,
relocations and an icon group. Old Watcom sections report zero virtual
sizes. The raw BSS pointer is zero. Copying those bytes from file offset
zero would put part of the executable into uninitialized globals. The
loader zeros this region and sets each of 122 import slots to its own VA.
No original executable, installer, codec or game DLL is launched.

The guest sees `C:\RICH4\rich4.exe`. Files are relative to the private
`game` directory, otherwise the directory containing Rich4Port.exe.
Keep the seven archives Data, Effect, help, jump, map, Panel and Speaking
with their .mkf extensions. The game's probe at 0x45011A reads DATA.MKF
and C:OVER.AVI. The installed EXE already continues after the size test
at 0x4502A5. There is no new disc patch. The negative control removes
only the private Over.avi and verifies the original error dialog.
The optional MAPDAT.MKF lookup fails locally and normal maps continue.
Guest writes are limited to RICH4.CFG and SAVE0.DAT through SAVE5.DAT.
No test links to a player file. Immutable assets can share storage with
a suite's own snapshot. Each run copies all mutable inputs.

### Display and input

The guest requests a 640×480 16-bit DirectDraw display. The host exposes
a fixed client of the same size, software surfaces with RGB555 masks,
a top-down DIB and temporary memory DCs for GDI. A BltFast rectangle
outside a surface returns DDERR_INVALIDRECT. At 0x412EC3 the first
Penguin frame can skip the dirty rectangle union. The later blit at
0x412F3C can receive uninitialized coordinates. The error return avoids
a copy outside the surface. Subsequent frames animate and accept input.

The native window, keyboard hook at 0x401010, callback at 0x4019DD
and 20 ms multimedia timer at 0x401F98 share one guest thread. The game
routes panels through 0x4018E7 and a stack of callbacks, with messages
0x401 and 0x402 to enter and leave. There are no separate native game
dialogs to stack or resize. The title menu uses 0x40257A, the board
0x417E26 and the price prompt 0x45367E. The client origin is the
guest screen origin. Host cursor warps translate to the desktop once.

Replay ticks advance at idle message polls. Clock reads inside spin waits
also advance virtual time. Key transitions, Shift+A, focus loss, held
keys, mouse movement and click pairs go through the queue. Focus loss
releases held keys. A system close dispatches synchronously because some
animation waits, including 0x45288D, discard most queued messages.
The Japan regression closes during a wait. The shutdown checks click Exit,
close the board and verify a missing file without an end event. The
separate native desktop test moves the frame, checks nonclient hit testing
and coordinates and posts a click on Exit through the native queue.
Physical mouse and keyboard input, monitor changes and DPI changes were
not tested. No test starts the original game.

### Media and limits

The verified installation has 21 identical 5,112-byte Indeo 4 AVI files
(312×160, 15 frames over one second, SHA-256
`da00efc0f0921f344d293c24c597861b3b678a5b379ec15aa4e813d2ccedf6eb`).
The host reports the AVI and CD audio devices as unavailable. The original
fallback continues with its own animation and local MIDI sequences.
The host copies PCM from DirectSound buffers and uses the Windows MCI
sequencer for the player's local files. No system volume change is made.
Verification is muted. Audible playback, CD editions, full-length videos,
other languages, updates and other hosts remain unverified.

The Watcom CRT looks up USER32.GetActiveWindow dynamically. The host
uses an internal guest token. Unsupported imports and dispatches stop
with diagnostics. Unexercised services include console I/O, thread creation,
environment mutation, auxiliary audio volume, path expansion, moves and
exception handling. The lift reported 149 bodies without a clean
terminator during discovery. No generated UNLIFTED abort stubs were found.
Sixteen explicit INT 6 sites in the Watcom math library have a trap
boundary. Unexpected execution in the player stops. The denominator
does not include targets missing from discovery.

### Revision-specific corrections

- At 0x459BC7 and 0x459BCF the Watcom callbacks use FNSAVE and FRSTOR.
  The pinned lifter emits comments for both. A synthetic pair reproduces
  this. The generated-source adapter checks the two instructions and
  both comments before adding calls to [watcom.h](../src/watcom.h).
  It transports the representable contiguous x87 stack, tags and control
  word using the pinned 80-bit converters. The save resets the control
  word and stack. Full x87 exception history, last instruction pointers,
  sparse stacks and extended arithmetic precision are outside this model.
- Slot 0 has one active player. A month-end report counted that player at
  0x439C9E–0x439CD5. Four lookup tables only contain rows for two to four
  players. Indexing a missing row at 0x438452 selected sprite 259 from
  an 83-sprite sheet. Both October and December controls failed at
  0x455B3A. The generator checks 18 relocated operands, then gives each
  table an additional one-player row in unused DGROUP padding at
  0x489C00. It uses the first position from the two-player layout. No
  participant, balance or game rule changes. The comparison image
  reconstructs all four layouts independently.

## Coverage

Coverage status is **Complete** on Windows x64 build 26300, zh-CN,
pcrecomp `c67cc094fe8264dc22783282f63ca9be243ff34b`. The final measurement reached
**741 / 3,178 entries (23.32%)** during gameplay and **3,178 / 3,178
(100%)** across all tests. The inventory has 1,361 lifted bodies and 1,817
dispatchable aliases. No exclusions or missing entries. The paired audit
passed. Both builds, generated sources, both logs and comparison reports,
an input manifest and the verified 2,503-file evidence archive are under
the final measurement's private retained directory.

| Measurement | Gameplay | Special | Compared | All tests |
| --- | ---: | ---: | ---: | ---: |
| coverage-6xghwt05 | 362/3,178 (11.39%) | 0 | 3,163 | 3,164/3,178 (99.56%) |
| coverage-58s99lpy | 362/3,178 (11.39%) | 0 | 3,178 | 3,178/3,178 (100%) |
| coverage-zb6ex6e6 | 522/3,178 (16.43%) | 0 | 3,178 | 3,178/3,178 (100%) |
| coverage-cnk9l15u | 638/3,178 (20.08%) | 0 | 3,178 | 3,178/3,178 (100%) |
| coverage-u1qf1u_c | 741/3,178 (23.32%) | 0 | 3,178 | 3,178/3,178 (100%) |

The first seven replays covered a new Taiwan game, settings, stage selection,
both supplied saves, a full turn, a purchase and saving and loading in fresh
processes. The fourteen gaps are in rich4.exe. They include sprite and map
loops at 0x408782 and 0x409F6D, a movie chunk reader at 0x450FEA, blits at
0x455DC4 and 0x456131, and CRT state and formatting at 0x458462, 0x459BC2
and 0x45D955. The second batch supplied bounded pixel loops,
valid surface descriptors, an FLI frame header and formatted-number arguments.
It also addressed the x87 save/restore difference described below.
The second inventory was unchanged. All 3,178 independently dispatched
entries matched and untested.txt was empty. The save survey continued.

### Save survey

The [smoke test](../tests/smoke.py) needs no original saves. A full run
requires the matching copies below. A skip invalidates the baseline.
Verification uses Windows build 26300, system ACP 936, 96 DPI, Big5
conversion and non-antialiased GDI text. Frame hashes apply to that font
and rasterization environment. Check a rendered frame before changing one.

| Input | Size | SHA-256 |
| --- | ---: | --- |
| SAVE0.DAT | 95,371 | `d3e5af5aea1f0bfd735fe087963e93ae969e8bb4676b0d88de6559d48c661c73` |
| SAVE1.DAT | 90,111 | `1bd634156b8f75dbf4181ca8392860cd6b3e94755537eea67ee081db04caf066` |

- The [menu tests](../tests/verify.py) load through the title panel and
  distinguish the header scan from the selected record read at tick 15.
  A fresh process rolls the US map into 24 October 2002. Loading that
  autosave, accepting a 55,000 purchase and saving on the 25th changes
  player two's cash at 0x94 from 313,273 to 258,273. The deposit at 0x98
  stays at 3,006,949. A decline control retained the original cash.
- The Island record from slot 1 is saved into slot 3. Load just this new
  file in a fresh process, save to slot 4 and roll again to a purchase
  prompt. Both newly written 90,111-byte files have digest
  `0219936e8826f533ab71910280da9b448c5b8f3de840a3b27e8324e07943d619`.
  They differ from the 2001 file at four serialized pointer fields.
  Compatibility was checked in the direction from the original to the
  port. Loading a port save in the original executable was not tested.
- The [extended survey](../tests/survey.py) starts Taiwan, China, Japan,
  USA, Star, Ancient, Dinosaur and Island without inherited state. Each
  test observes the selected map and family at offsets 8 and 10 and a
  four-player count at 12. It carries just the new save to another process,
  then rolls and continues. Japan and Star also reach the next autosave.
- The manual record's first cash field at 0x2C varies across 5,999, 6,000
  and 6,001. The original purchase prompt appears for the last two.
  The next day's autosaves contain 5,999, 0 and 1 respectively with
  150,000 still deposited. Control, one-month and 600,000-target Taiwan
  saves differ only at the expected setting. The fields at 0x2682 and
  0x2686 hold 30 and 600,000. A player or rival reaching the target
  selects the next-map screen or the load panel, respectively.
- The prepared US records advance 31 October and 31 December through a
  statement with one survivor. The saved dates become 1 November 2002
  and 1 January 2003. The deposit reaches 3,307,643 in both.
- The serializer writes four 15-byte hands and item rows followed by a
  30-byte deck count array at 0x4030AF–0x4030DC. The tests select each of
  30 cards with a matching decrement in the stock and each of 13 selectable
  items, checking the panel return identifier and two frames. Some cards
  require a valid target. Selection alone does not demonstrate every effect.
  Item positions 14 and 15 produced empty panels in exploratory controls.
- Twenty-three routes use the new US autosave. The map header at 0x274B
  identifies 118 nodes of 40 bytes each. Copy the coordinates of a valid
  node and its linked predecessor into the player's position at 0x80.
  The eleven-step roll reaches the three timed games, bank, lottery,
  news, fate, magic house, hospital, jail, store, tickets and property.
  One unchanged route is ordinary. No data is injected into a live game.
- At event tiles, preserve the two permutations and their cursors at
  0x26F2. Swap one event into the next draw. Try all 36 news and 37 fate
  identifiers. The checks at 0x448BE2 and 0x44BB4B can reject or replace
  an event. The 73 runs added 103 gameplay entries without losing any.
  The final report counts 45 ordinary processes (499 entries) and 145
  prepared processes (679 entries, 242 additional). No special calls
  were used. Failed experiments and shutdown checks have no gameplay hits.

### Compiled entry comparisons

[paths.py](../tests/paths.py) constructs a reference image from the checked
EXE, verifies the private image byte for byte and reads deterministic
[inputs](../tests/fixtures.tsv). [probe.c](../tests/probe.c) is linked only
to the verification executable. It dispatches each VA in the actual
generated table. The trace checks the requested VA including aliases and
the owner body. Unicorn runs only the reference side. Each test checks
the transfer, GPRs, defined arithmetic flags, modeled x87 values, control
word and modified pages including the stack. A call's real return address
is verified before matching it to the lift's return marker. The probe
records one row per entry with input and result digests.

There were 1,898 call, 264 jump, 1,000 return and 16 interrupt boundaries.
At an explicit CD 06 the reference stops at the instruction and the lift
must enter the trap hook with the matching address and code. No faulting
execution earns credit. Service behavior beyond each boundary needs
separate tests. The pinned differential runner also checks 40 cases
at 0x4420D5. Its result does not add a second entry.

### Remaining gameplay groups

All entries below passed independent comparisons. Of 2,437 entries
unobserved during play, 1,739 are aliases. A jump to a label within the
same body does not use the dispatch stub. 78 aliases were actually
dispatched. The other 698 gaps are bodies. The retained groups.csv lists
each address, owner, classification and hits. The ranges end immediately
before the next row. These are limits of this installation's save survey.
No entry is declared dead.

| First VA | Unhit bodies | Representative evidence |
| --- | ---: | --- |
| 401000 | 1 | 403D69 is a jump into panel cleanup. New, empty and occupied slot panels exercised the normal callbacks. In-body cleanup did not dispatch this VA. |
| 404000 | 17 | 404815 and 40671D are alternate entry paths around setup and selection. All eight starts, the target result, loading and cancellation did not dispatch them. |
| 407000 | 39 | 40A0B1 and 40CC56 depend on map coordinates and actor links. Adjacent nodes, intersections, purchases and multiple maps were exercised. Extra object link combinations were absent in the retained records. |
| 410000 | 41 | 4113BF and 414EBE depend on display or timer transitions. Tried nested options, help, hotkeys, date, return and all three timed games. Available inputs did not select the other timed branches. |
| 418000 | 5 | 4186E8 and 41D559 depend on input or player state. Both manual and automated turns, a loss, purchases and returns did not dispatch these entries. |
| 41E000 | 114 | 41E69E reads an actor flag before applying an effect. 42062B is a table-selected action. All 43 inventory selections, purchases and AI turns leave combinations of player, object and target predicates unsatisfied. Selecting an unavailable target by calling its callback would bypass the menu. |
| 42C000 | 81 | 42D0EF is a sorting callback and 431222 uses a panel-specific object. Store, property, lottery and bank visits and a multi-player round did not yield all item, transaction and panel states. |
| 437000 | 19 | 439F0D consumes random values and 43D7BF evaluates player effects. A full statement, the year change, different boards and event permutations exercised their parent paths. No independent menu choice for the remaining random and status combinations was identified. |
| 441000 | 31 | 44101D checks the active player and 446656 uses a selector state. Tried the two supplied inventories, each individual card and item, targets and cancellation. A valid target for every effect was not present on those turns. |
| 448BE2 | 35 | News and fate selection filters the two decks. For instance 44D8CF belongs to a map-dependent variant behind 44DC4D. The US permutation survey cannot select every other map's alternate effect. Other maps were loaded from their own records without transplanting map data. |
| 44F000 | 23 | 450BB1 and 45156F serve alternate graphics and AVI paths. Tested local stills, rendered animation and missing media. The unsupported video device is chosen outside save state. |
| 455000 | 18 | 45525C and 455628 occur in drawing tables. RGB555, alternate panels, overlays, effects and timed games did not select the other format or operation combinations. |
| 456D00 | 274 | 4573D6, 45C62E and 45F4C6 are compiler/runtime and math branches. Locale, file, time and allocation calls ran during normal startup. No valid menu save requests CRT faults, other console modes or processor workarounds. |

### Reproduction

Use a full source checkout and PowerShell 7 on the verified host.
Keep both build logs. Run each command only if its predecessor succeeds.

```powershell
.\build.cmd --self-test
.\build.cmd rich4 --game "D:\Games\Rich4" --test
.\build.cmd rich4 --game "D:\Games\Rich4" --verify --coverage *> .work\fullcov.log
.\build.cmd rich4 --game "D:\Games\Rich4" --verify *> .work\fullreg.log
$python = ".work\tools\windows-x86_64\venv\Scripts\python.exe"
& $python games\rich4\tests\audit.py .work\fullcov.log .work\fullreg.log
```

The [paired audit](../tests/audit.py) checks all 190 input scripts,
432 frames and 195 save files per suite. It compares configuration files
and replay logs after removing entry counters. It checks the two probe
reports byte for byte, matches every bitmap to the guest trace and
requires a complete ordered inventory and an empty untested list.
An original save mismatch, changed address list, missing evidence or
unexplained output difference reopens the survey.

The private measurement root is
`.work/rich4/coverage-u1qf1u_c/`. Preserve the run folders referenced by
the two logs, including the separate desktop, close and error runs.
The earlier 117-replay measurement is `coverage-cnk9l15u`. Its audit used
the smaller case count. Both inventories have SHA-256
`dc7521094c99246469b6c71d401d61c451e5ade9616eed1a481a75af29cb79f0`.

## pcrecomp reuse review

Reviewed after retaining the complete Windows baseline. A second lift used
the checked original, the 18 verified report operands, the retained catalog,
the pinned `drive32.lift_image` and no extra seeds. The returned addresses
matched the linked table and blocks.txt in order. Seven of eight C chunks
and recomp_part.c matched immediately. The remaining chunk differed only
by the Watcom include and the save and restore calls. Applying those edits
reproduced all chunks byte for byte. The private retained/review.log
records the comparison.

| Candidate | Evidence and ownership |
| --- | --- |
| Discovery, switches, dispatcher and stack | The pinned decoder and lift recovered the 1,817 aliases with no additional targets, catch records or instruction errors. No jump-table rewrite, custom seed, manual override or stack cleanup rule was required. Keep these in pcrecomp. The host uses the pinned register, flag, address, alias and return macros. |
| x87 save area | The generic lifter intentionally leaves FNSAVE and FRSTOR paired as no-ops. Its 28-byte environment helper does not export a live 108-byte register image. The Rich4 adapter handles the two checked CRT callbacks with the existing fp_st80 and fp_ld80 helpers. The synthetic regression and real probes show why the memory write matters. A general implementation would also need noncontiguous tags, condition bits, exception state, pointers, precision and the ring backend. Keep this limited adapter local. [Swordman](../../swordman/docs/port.md) does not use it. |
| PE host and testing | Rich4 and Swordman have identical binary lookup, checked stdcall callbacks and page allocation routines. These are candidates for a future shared Windows Ports PE host change tested against both games. The two ports have different import ranges, services, CRT startup, image assumptions and event clocks. Keep the per-title bindings local and the build, instrumentation, replay and union report in Windows Ports. The independent probe uses the existing trace hook with game-specific inputs. |
| Game facts | The Watcom section layout, IAT addresses, CP950 policy, menu dispatch, media fallback, report row selection, save offsets and permutations belong to Rich4. The shared Windows toolchain has no title-specific code. |

No extraction or revision change. The dependency remains clean at
`c67cc094fe8264dc22783282f63ca9be243ff34b`.
