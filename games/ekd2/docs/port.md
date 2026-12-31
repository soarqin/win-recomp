# EKD2 port notes

[Build](../README.md) · [Changes](../CHANGELOG.md) · [Windows Ports](../../../README.md)

## Input and translation

Windows 11 Pro x64, build 26300. The supported file is the installed 284,000-byte `EKD2.EXE` with SHA-256 `df3961483b8f117fa5827c73f8f11c0672012a1d0b1e8a0a98e1a8eb4e4fc1ab`. Start with no arguments. The separate `EKD2.ORI` differs at file offsets 0x12AC6–0x12AC7 and is unsupported. The generator checks the executable before using offsets. No original code or data files are changed.

There is one NE module, EKD2, with seven code and 32 data segments. CS:IP starts at 001:001A. SS and DGROUP use selector 39. The selector step is one. The module imports KERNEL, GDI, USER, COMMDLG, MMSYSTEM, TOOLHELP and WING. The checked executable supplies 59 resources at runtime. The lift runs natively. Unicorn is confined to the test probe.

- The indirect startup walk at 001:05C8 reads 21 far pointers from DGROUP 1CA4–1CF7 in reverse order. The first strict miss was 007:8D86. Each initializer starts with a far call. The CRT also pops the return to 001:00A7 into DS:1C52 and resumes through an indirect jump. The [generator](../generate.py) distinguishes the callback tables from other selector relocations into text.
- The [link adapter](../link.py) marks embedded CP950 pools before speculative descent. For example, 007:1F5C is the string passed to MessageBox at 007:1C47. The pool at 007:6AF6 contains the credit line. Treating these bytes as instructions produced spurious branches. There are no manual dead-code exclusions.
- Arithmetic immediates with chained fixups need the resolved selector or absolute import. At 004:14DE the immediate is KERNEL.114 (one) and at 007:2E4E the operand is selector 30. Reading the chain links instead changed flags or DX. The adapter changes decoded operands only. [Synthetic cases](../tests/test_ekd2.py) cover the chain and the revision guard.

## Host behavior

The guest works under `C:\EKD2`. Reads of drive-relative files such as `C:MARK.E2` use a flat local data directory. DOS writes are restricted to E2S saves and MSAVE.E2. The game uses its ZIKU.16P font. The host converts menu and message box text from CP950. The 640×480 virtual display has a 640×440 play area. WinG uses a 640×456 surface. A palette change repaints the last presented indices, including the parts of a map the game leaves untouched during a fade.

The guest registers the 007:1942 message hook for its own task. It sees the serialized Win16 MSG. Native pointer-bearing messages unrelated to EKD2 go to the native default procedure. WM_CLOSE must reach the guest before destruction so the exit question can be cancelled. The normal path at 007:D068 destroys the window and then calls TerminateApp. A separate replay cancels, checks the title again, accepts exit and requires window destruction and process termination without a scripted end.

The video adapter supplies a child window for the AVI driver's 16-bit window queries. On this machine, MCI opened the movie but a 64-bit Video for Windows frame decoder was unavailable. The port reads 320×240 Cinepak frames through FFmpeg and uses the MCI playback position for timing. The optional movie replay checks visible motion in `@PEN.AVI`, skips it, and requires the title screen again.

The test clock advances with guest calls. The player uses the real clock. Input is posted at PeekMessage counts on a private desktop. A click spans 20 polls so later rows of the guest's button loop can sample it. The shop test holds for 100 polls and moves the pointer while pressed. Playback checks mute audio. Physical input, CD music, full-length movie sync, old Windows Help, other Windows locales and the original program under winevdm have not been verified.

## Coverage

**Coverage status is Complete on Windows x64.** See the [evidence and remaining gameplay paths](coverage.md). Use the following commands from the project root.

```powershell
.\build.cmd --self-test
.\build.cmd ekd2 --game "D:\Games\EKD2" --test
.\build.cmd ekd2 --game "D:\Games\EKD2" --verify --coverage
.\build.cmd ekd2 --game "D:\Games\EKD2" --verify
```

The first five replays reached 1,844 of 7,001 entries (26.34%). The expanded first battle and shop suite reached 3,572 (51.02%) in 18 ordinary replays. Adding the opening movie and three prepared saves brought that to 3,613 (51.61%). Travel to Longzhong and deployment at Xinye brought the 24-replay baseline to 3,771 (53.86%). The [expanded survey](coverage.md) reached 4,258 (60.82%) in 158 replays, gaining 487 entries without losing a baseline hit. The final two inventory cases added 004:D868 at the 15-item limit, reaching 4,259 (60.83%). The ordered inventory stayed unchanged.

| Measurement | Entries |
| --- | ---: |
| Ordinary replays | 4,035 |
| Prepared saves | 3,810 (224 additional) |
| Gameplay | 4,259 / 7,001 (60.83%) |
| Special entries | 0 |
| Compiled comparisons | 7,001 (2,742 additional) |
| All tests | 7,001 / 7,001 (100%) |
| Exclusions and untested entries | 0 |

The generated inventory has no unresolved call stubs. The default FatalExit and FatalAppExit stubs have no gameplay hits. KERNEL.113, 114 and 178 are absolute imports. No captured run required those stub bodies. Full comparisons reached 3,282 call boundaries, 2,826 branches, 862 returns, 17 indirect transfers and 14 interrupts across 267,763 reference instruction visits. Reversing probe order produced identical rows. The separate segment 2 differential check matched 64 instruction vectors.

[The comparison driver](../tests/paths.py) links the compiled segments and dispatch object to a separate probe. Each input begins at its own verified entry and runs to a checked call, return, branch, indirect transfer or interrupt boundary. Checks include registers, defined flags, memory and return frames. A full-segment REP STOSW at 001:0FF2 requires more than 32,768 instruction visits. The probe retains each result in probes.tsv. This measure does not imply that all paths inside a function or all scenarios were played.

### Save survey

The [replays](../tests/survey.py) carry one 20,051-byte ROUND.E2S at a time to a fresh installation copy and select it through the title menu. The first Xinye hall save hashes to `4d8475b7063821fed51e852b866509840610d43888282d0408d4f56edd108b58`. Its restored frame matches the original hall and a new save is byte-identical. The party talks to nine officers, meets the messenger and consults Liu Bei. Verification covers the battle objective, map, enemy information, unit list, retreat, end-turn commands and Xiahou Dun's withdrawal. The battle menu has no normal save command. Repeat it from the messenger save.

The return to Xinye opens shops, the meeting place, the regional map and the council. A purchase for Zhuge Liang takes the balance from 500 to 400. Reloading the new save checks the officer panel and the inventory. Prepared copies change only the little-endian balance at byte offset 2070. The second item slot at offset 6751 records 255 for empty and 0 for the purchased scroll. These offsets apply to this specific state and revision.

Balances of 99, 100 and 101 produce (99, 255), (0, 0) and (1, 0) for the balance and item slot. The insufficient-funds path adds 004:EB46 and 004:EDF1. Every prepared replay starts by selecting its own copy from the menu. The saved copy from the victorious return to Xinye has SHA-256 `e19ef4a2cde057e5241d17385bce39ff71c2ac149e97193765af557706960325`. That file also starts the Longzhong route and the second battle. Six officers join the two compulsory participants by dragging their portraits. The replay checks the full roster, the objective, the field and the first enemy phase.

### Reproduction

The [full survey](coverage.md) records the selected script points, save checks and remaining gameplay groups. Retain both verification logs and the referenced directories. Run the [parity checker](../tests/parity.py) with the managed Python after both builds finish successfully.

```powershell
$python = ".work/tools/windows-x86_64/venv/Scripts/python.exe"
& $python -m games.ekd2.tests.parity COVERAGE_LOG PLAIN_LOG
```

The checker compares independent replay inputs, stills, settings, E2S files and probe rows. It verifies each bitmap against the actual hits, checks prepared menu loads and requires exact integer counts in the report. Movie frames follow MCI's clock. Both verification modes require motion and check the return to the title after skipping the opening.

### Toolchain review

Reviewed after retaining the matching builds, scripts and results. Keep pcrecomp at `c67cc094fe8264dc22783282f63ca9be243ff34b` on `soarqin/pcrecomp:win-recomp`. The checkout is clean. No extraction, publication or pin change was made.

- **Discovery and data.** [generate.py](../generate.py) supplies 38 distinct seeds through the existing `ne_link --seeds` interface. All are emitted. They comprise the CRT continuation, the message hook, 21 startup targets and 15 application callbacks. [link.py](../link.py) reserves 21 verified CP950 pools in the native CodeMap before descent. The [Civ2 adapter](../../civ2/link.py) instead identifies Borland exception and type records in holes after descent. Neither the callback addresses nor the pool boundaries define a general NE rule.
- **Arithmetic relocation candidate.** The pinned `ne_lift.apply_huge_fixups` applies additive KERNEL.113/114 fixups. Its immediate resolver handles MOV and PUSH. EKD2 follows non-additive selector and absolute-import chains with `gen_image.chain_offsets`. Comparing decoded operands before and after this adapter found 436 changes, comprising 244 AND, 188 ADD and 4 SUB operands. Examples include 004:14DE (1) and 007:2E4E (30). The [synthetic chain test](../tests/test_ekd2.py) exercises both relocation types without changing input bytes. General handling belongs in the lifter if extended to other NE modules. The current adapter assumes a single selector space and a restricted set of relocation types. Civ2 has multiple modules and a separate x87 override. Keep this narrow adapter local until displacement-only, additive and cross-module cases have independent positive and negative tests.
- **Emitted code and host.** There are no post-generation C edits, additional CPU helpers, custom switch recovery, return-frame patches or dispatcher changes. The pinned backend provides `b_ret`, `recomp_call_guest`, message serialization and the INT 21h extension point. The two stack argument writes add the Win16 caption and skip the drive prefix on sound reads. They leave stack cleanup to the original host functions. CP950 resources, the single-task hook, the About command, the ending filename, save policy and scenario fields remain with EKD2. Shared staging, replay and coverage stay in Windows Ports. The entry checker already reuses the Civ2 implementation.
