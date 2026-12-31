# Civ2 save survey

The [Linux x86-64 measurement](port.md#linux-x86-64) has its own replay and platform status. The figures below refer to Windows.

**Coverage status is Complete on Windows x64.** Gameplay reached **17,125 / 36,297 (47.18%)**. Special cases added 20 entries. Independent comparisons supplied the remaining 19,152 for **36,297 / 36,297 in All tests (100%)**. Both `untested.txt` and `excluded.txt` are empty. See the [completion checks](../../../docs/adding-a-game.md#completion-checks).

This review covers one Chinese 2.7.8l Scenario Editor installation on Windows x64. The survey checks repeatable single-player states loaded by the supplied program. Its scope excludes multiplayer sessions, hardware fault injection and a complete playthrough without prepared positions. **All lifted entries remain in the denominator**, including code outside those test conditions. See the [measurement and reproducible commands](port.md#current-measurement).

## Repeatability and evidence

The counted and regular builds produced identical entry reports and matched on all 142 replay scripts, 1,349 frames and 222 save and score files. Both included the original AVI check and two separate window regressions. The first attempts exposed missing focus after the aerial overlay closed and inherited Ctrl state at startup. The final runs restored the owner and focus, and started the test thread with a clear keyboard state. The checked inputs and expected frames are unchanged.

The private report is `.work/civ2/coverage-j_qmo6tq/`. Its `retained/` folder holds the generated tree, both player builds, the regular comparison report, verification logs, negative controls, metadata ledger and SHA-256 inventory. The regular report also remains in `.work/civ2/comparisons-8f59yoes/`. Keep the original replay directories with those logs. See [reproduction](port.md#reproducing-a-coverage-audit) and the [reuse decision](port.md#review-after-the-entry-audit).

## Entry inventory

The [linker adapter](../link.py) distinguishes Borland registration tables and type descriptors from callable routines. The pinned decoder can recover a function at the target of an offset or far pointer even when recursive descent found only data there. In this revision an exception registration loads a table address into AX and BX before calling global `091:0000` or `091:36A9`. The latter also has near callers in the same segment. The adapter checks the instructions and relocation chains, follows references between records, checks the class and type information references and rejects unexpected incoming references. Every span starts at a segment boundary or after a return and optional alignment byte. No exported entry may fall inside one.

One speculative decode began in the seventh of seven adjacent pointer descriptors at CIV2-local `065:9661–9706`. Each has a ten-byte header, a far type reference at byte six and a terminated type name. The next procedure starts at `065:9707`. For example, the apparent branch to `065:96F8` starts in the header of the last descriptor. Preserve the record bytes in the memory image. Only instruction recovery changes.

| Evidence for the data span | Spans | Removed labels |
| --- | ---: | ---: |
| Exception registration | 230 | 593 |
| References from other records | 50 | 191 |
| Class descriptors referenced from DGROUP | 5 | 58 |
| Runtime type information | 1 | 2 |
| Total | 286 | 844 |

The 286 spans include both tables already recognized in the preceding inventory. The address delta from `coverage-l5d52qle` to `coverage-u4n73uzn` removed 844 labels and added none. No removed label appeared in any of the 142 baseline bitmaps. The private `metadata.tsv` lists each address, span and classification. The 36,297 remaining entries include all error paths, aliases, conditional branches and unsupported routes. The exclusion list is empty.

## Compiled entry comparisons

[The checker](../tests/paths.py) links [the probe](../tests/probe.c) against the actual segment and dispatch objects from the current player build. A separate verification process loads the probe. Each emitted label is dispatched by its global selector and offset, including secondary entries. The trace hook checks the first label and stops at the next one. Direct calls into host APIs, indirect transfers and software interrupts stop at their own boundaries. Internal branches in the same compiled body continue. No probe interface is linked into the player.

The reference verifies all three original hashes, reconstructs the complete relocated image and checks it against the build. Unicorn runs the original 16-bit instructions on a synthetic address space shared in layout with the compiled CPU. Both start with a fresh 0x110000-byte arena, paragraph bases, the relocated bytes of the selected segment, explicitly initialized registers, two x87 operands of 1.0 and the [fixture overrides](../tests/fixtures.tsv). Overrides supply finite loop counts, nonzero divisors, scratch buffers, jump table indices and callback pointers. Every executed instruction must still match its original relocated bytes. The test exercises one path per entry. It does not model the protected-mode descriptor tables, execute an imported service or establish coverage of all paths.

Compare the destination, general and segment registers, defined arithmetic flags, direction and interrupt flags, x87 control, stack position and values, and the entire memory arena. The return check reconstructs the destination from the compiled stack after checking cleanup and compares it with the x86 return. Calls check the continuation on the stack. The floating-point comparison uses the host's double precision, including conversion of the largest finite extended value to infinity. A fault, an unknown transfer, a mismatch, a missing dispatch or exceeding the instruction or process budget fails verification.

The private `probes.tsv` records the local and global addresses, registers, overrides, reference instruction count, final instruction, boundary, destination, defined flag mask and result digest. The result digest covers registers, target, floating-point state and the final bytes written by the reference. The checker compares the full arena before producing this digest. Keep the generated sources, fixture definitions and module hashes with each measurement.

The instrumented run dispatched 36,297 entries separately. Across 312,274 reference instruction visits, 22,449 paths reached a branch or fall-through boundary, 11,067 a call, 2,665 a return, 74 an indirect jump and 42 a software interrupt. Reversing the dispatch order reproduced every row. Nine negative controls rejected a different target, EAX, ESP, carry, a call stack byte, a return frame byte, x87 control, ST(0) and a zero divisor. The first run exposed omitted x87 control-word operations in the conversion routines. The adapter now emits the stack loads and stores. A [synthetic check](../tests/test_paths.py) exercises both instructions.

## Evidence by input

The 32 ordinary cases outside the scenario and map sweeps cover 15,037 entries. Adding the 37 scenario pairs reaches 16,339. The 11 standalone maps and one custom world bring that to 16,399. Eighteen prepared positions bring gameplay to 17,125. The six special processes add 20 entries to the union. These contributions depend on the order of the groups.

- [Scenario pairs](../tests/scenarios.py) validate the complete installed list, file digests, trigger counts, dialog sequences, save lengths and event block offsets. Each pair saves alongside its scenario, starts a new process, selects only that save, checks the rules lookup where applicable and opens the advisor. The 419 trigger declarations are a file inventory. They do not measure conditions executed. Of the 37 first halves, 16 have at least one hit unique to that replay. Only three reloads have any unique hits, totalling 19. The rest still check restoration and resource paths.
- [Maps](../tests/maps.py) verify all standalone map hashes against the directory listing and compare dimensions against a newly written save. The separate custom game checks land, shape, climate, temperature and age before difficulty selection. The last batch gained 57 gameplay entries relative to the 130-run set including prepared saves. Six of the former special-only hits now have ordinary coverage.
- [Cities and conquest](../tests/campaign.py) exercise city panels, cancellation, aerial view, mining, road and irrigation orders, and automation. For conquest, advance the editor save to turn 520 and year 1950, then remove five opponents through the game's own interface. Verify the resulting zero units, two owners and city coordinates in `duel.sav`. Insert one attacker, update count, active unit, visible tile and ownership, reload and take the last enemy city. Require elimination, history, score, hall of fame and menu. This tests a constructed conquest. The city panels and final capture contributed 219 and 89 unique hits respectively.
- [Event controls](../tests/endings.py) replace only the private Atlantis script. Compare grants of zero and 431. Both balances start at 11. After reloading, turn 2 has 12 and 443, and turn 4 has 14 and 445. This verifies a single grant on the intended turn. A turn 1 creation changes the unit count from 37 to 38 without changing the balance. These five runs are special, as is the [direct ship preview](port.md#direct-display-entry). The grant and unit scripts together account for 17 additional entries, the preview for three.

## Gap review

Generate this table with [survey.py](../tests/survey.py) after [audit_campaign.py](../tests/audit_campaign.py). The tool requires all 89 local code segments exactly once. It also emits `segments.csv` for individual segments. The first gap in each row is an address for finding the group. It need not implement the representative feature. Groups can contain mixed-purpose routines and unconfirmed entry boundaries. The last column counts special hits inside the gameplay gaps.

| Module and local segments | Gameplay | Gaps | First gameplay gap | Special only |
| --- | ---: | ---: | --- | ---: |
| SMEDSNET 1–2 | 66 | 698 | 001:001B | 0 |
| CALLBACK 1–2 | 67 | 284 | 001:0010 | 0 |
| CIV2 1–2 | 671 | 1,164 | 001:0018 | 0 |
| CIV2 3–8 | 646 | 798 | 003:0000 | 0 |
| CIV2 9 | 177 | 614 | 009:001A | 0 |
| CIV2 10–13 | 237 | 772 | 010:0000 | 0 |
| CIV2 14–16 | 539 | 700 | 014:0000 | 14 |
| CIV2 17–19 | 627 | 305 | 017:00FF | 0 |
| CIV2 20–26 | 1,244 | 607 | 020:0115 | 0 |
| CIV2 27–32 | 1,922 | 1,688 | 027:013C | 0 |
| CIV2 33–38 | 1,916 | 1,078 | 033:0024 | 1 |
| CIV2 39–43 | 1,648 | 1,853 | 039:003E | 0 |
| CIV2 44–52 | 3,024 | 1,784 | 044:0013 | 2 |
| CIV2 53–61 | 864 | 676 | 053:00EC | 3 |
| CIV2 62–68 | 1,569 | 1,006 | 062:0017 | 0 |
| CIV2 69–73 | 55 | 1,068 | 069:0000 | 0 |
| CIV2 74–79 | 1,750 | 3,483 | 074:0036 | 0 |
| CIV2 80–85 | 103 | 594 | 080:0000 | 0 |

## Disposition of remaining groups

The review used local module addresses, references to resources in the lifted functions, caller paths and the saved hit sets. The conclusions concern practical test inputs for this edition. No claim of dead code or exhaustive branch coverage follows from a zero.

| Group | Attempts and reason for stopping the save sweep |
| --- | --- |
| SMEDSNET, CALLBACK | Every boot initializes both DLLs. Loaded campaigns request timer callbacks, including during long turn processing. More network paths need a compatible peer and session. Delivery failures, callback reentry and different device timing require host controls beyond a saved position. |
| CIV2 1–2 | Startup, repeated profile creation, file IO and teardown run on every launch. A different allocator, runtime exception or failed startup requires host changes. A valid alternative save is read only after initialization. |
| 3–8, 10–13 | Open all eight editors and the icon view, create an event and cancel another. File replacement, editor-specific backup paths, alternate icon formats and failed writes depend on the on-disk project and editor operations. Loading further game positions does not select those operations. |
| 9, 14–16 | The event editor and cheat controls run on a real reloaded editor position. Cross-check event loading in all supplied scenarios and execute two controlled script actions. Debug displays in segment 14 have no observed normal trigger. Matching more conditional events requires an exact actor, action and script or a replacement script. Substitutions remain special. |
| 17–19 | Check root and nested saves, rules overrides, new profiles, automatic saves and event blocks. Other versions, damaged files, bad volumes and interrupted writes lack a valid input in the catalog. |
| 20–26 | Cover map sizes, all standalone terrains, zoom, grid, movement, settled and automated orders. The remaining rendering and path variations depend on viewport, transient selections and terrain or unit combinations. The full supplied map set has been exercised. |
| 27–32 | Exercise F1–F12 in early and populated worlds, the city panels, purchase and rename cancellation, Civilopedia, options and government. Additional selections are interactive combinations of focus, view state and available projects. No further distinct report or city-state fixture was identified in the saved set. |
| 33–38 | Vary shield counts across completion, select alternative wonders and all three ship component classes, build and launch, check growth, turn 100 and settler actions. More results such as famine or blocked construction need correlated city inventories, terrain yields and intervening AI choices. Arbitrary record edits without those relations would not establish a valid normal save. |
| 39–43 | Vary treaty responses from the same demand. Exercise alliance, technology and tribute choices, government, spy missions, trade and capture. The remaining negotiation tree depends on exact histories, relative strengths, ongoing war and AI response. No further reproducible paired states were found among the supplied scenarios. |
| 44–52 | Exercise alternative world parameters, scenario turns, defeat, voluntary and scheduled retirement, a synthetic conquest and a synthetic space victory. Strategy, barbarian activity, counterattacks and alternative AI choices vary with turn history. A forced dispatch to an AI decision would bypass its prerequisites. |
| 53–61 | Run intro and no-disc paths, the council, palace, aerial view, ship and ending screens. Only the ship preview uses a fixed direct call. Other codecs, missing CD tracks and device errors require a different media environment. Individual presentations also depend on the preceding sequence of events. |
| 62–68 | Inspect original dialog pixels and exercise list, combo, edit, menu and drawing paths across normal and scenario resources. Unseen window and error branches depend on unavailable resource variants, message order or failing allocations. |
| 69–73 | The compression library has internal calls through segments 69 and 73. Segments 70–72 never ran on the supplied files or on any newly serialized save. No compression-mode switch or alternative compressed save was identified in this edition. |
| 74–79 | Use the original graphics, varied scenario assets, PCM and no-output controls and Indeo playback. Alternative image encodings, resource faults and OS or multimedia service failures require host or asset changes. |
| 80–85 | Segments 80 and 81 have no observed hits. Their references from the window and text helpers and the compiler runtime and error branches in this range offer no known independent save prerequisite. The entry comparisons cover these paths independently of gameplay. |

Reopen the survey for a distinct reproducible save route, a new release, any change in the ordered inventory or an unexplained difference on a retained case. Candidate investigations include a real multiplayer session, a compatible original save round trip and additional scripted actor conditions. The first two require an environment beyond this single-player set.
