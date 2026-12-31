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

**In progress.** Use the following commands from the project root.

```powershell
.\build.cmd --self-test
.\build.cmd ekd2 --game "D:\Games\EKD2" --test
.\build.cmd ekd2 --game "D:\Games\EKD2" --verify --coverage
.\build.cmd ekd2 --game "D:\Games\EKD2" --verify
```

The first five replays reached 1,844 of 7,001 entries (26.34%). The expanded first battle and shop suite reached 3,572 (51.02%) in 18 ordinary replays. Adding the opening movie and three prepared saves brought that to 3,613 (51.61%). The current 24 replays include travel to Longzhong and deployment at Xinye.

| Measurement | Entries |
| --- | ---: |
| Ordinary replays | 3,769 |
| Prepared saves | 1,831 (2 additional) |
| Gameplay | 3,771 / 7,001 (53.86%) |
| Special entries | 0 |
| Compiled comparisons | 7,001 (3,230 additional) |
| All tests | 7,001 / 7,001 (100%) |
| Exclusions and untested entries | 0 |

The generated inventory has no unresolved call stubs. The default FatalExit and FatalAppExit stubs have no gameplay hits. KERNEL.113, 114 and 178 are absolute imports. No captured run required those stub bodies. Full comparisons reached 3,282 call boundaries, 2,826 branches, 862 returns, 17 indirect transfers and 14 interrupts across 267,763 reference instruction visits. Reversing probe order produced identical rows. The separate segment 2 differential check matched 64 instruction vectors.

[The comparison driver](../tests/paths.py) links the compiled segments and dispatch object to a separate probe. Each input begins at its own verified entry and runs to a checked call, return, branch, indirect transfer or interrupt boundary. Checks include registers, defined flags, memory and return frames. A full-segment REP STOSW at 001:0FF2 requires more than 32,768 instruction visits. The probe retains each result in probes.tsv. This measure does not imply that all paths inside a function or all scenarios were played.

### Save survey

The [replays](../tests/survey.py) carry one 20,051-byte ROUND.E2S at a time to a fresh installation copy and select it through the title menu. The first Xinye hall save hashes to `4d8475b7063821fed51e852b866509840610d43888282d0408d4f56edd108b58`. Its restored frame matches the original hall and a new save is byte-identical. The party talks to nine officers, meets the messenger and consults Liu Bei. Verification covers the battle objective, map, enemy information, unit list, retreat, end-turn commands and Xiahou Dun's withdrawal. The battle menu has no normal save command. Repeat it from the messenger save.

The return to Xinye opens shops, the meeting place, the regional map and the council. A purchase for Zhuge Liang takes the balance from 500 to 400. Reloading the new save checks the officer panel and the inventory. Prepared copies change only the little-endian balance at byte offset 2070. The second item slot at offset 6751 records 255 for empty and 0 for the purchased scroll. These offsets apply to this specific state and revision.

Balances of 99, 100 and 101 produce (99, 255), (0, 0) and (1, 0) for the balance and item slot. The insufficient-funds path adds 004:EB46 and 004:EDF1. Every prepared replay starts by selecting its own copy from the menu. The saved copy from the victorious return to Xinye has SHA-256 `e19ef4a2cde057e5241d17385bce39ff71c2ac149e97193765af557706960325`. That file also starts the Longzhong route and the second battle. Six officers join the two compulsory participants by dragging their portraits. The replay checks the full roster, the objective, the field and the first enemy phase.

### Remaining survey

| Segment | Gameplay | Eligible | Examples still outside gameplay |
| --- | ---: | ---: | --- |
| 001 | 86 | 317 | 006D, 043B alternate DOS calls, 089F fatal exit |
| 002 | 15 | 19 | 0080 memory query, 00F6–00FA return helpers |
| 003 | 25 | 111 | 0160, 0190, 01AB transfer paths |
| 004 | 1,186 | 1,761 | 0029, 00BE, 00C2 |
| 005 | 705 | 1,551 | 18EF, 1932 menu state and 1B20 cursor selection |
| 006 | 802 | 1,455 | 0346, 0354, 0364 |
| 007 | 952 | 1,787 | 0C26 CD playback, 1432 dialog exit, 1C34 failed movie |

The installation supplied no E2S campaign saves or audio CD. CD audio open reported MCI 266. The new-game routes exercise SNR0, leaving the SNR1–SNR5 chapters, later opportunities for allied and enemy actions and endings unverified. No unreachable-code conclusion follows from these gaps. Continue from the post-Bowang save and the Xinye script in `tests/survey.py`. Extending end-turn input without issuing unit orders reached the fire event and Zhou Cang's dialogue during the sixth enemy phase. Resume the dialogue before choosing the next order, record the outcome, and save again when the city menu returns.

Use the [parity checker](../tests/parity.py) after retaining the two build logs. With the managed Python, run `python -m games.ekd2.tests.parity COVERAGE_LOG PLAIN_LOG`. It compares replay inputs, stills, save files and probe rows. Movie frames follow MCI's clock. The test requires two different nonempty movie frames and the checked title screen after a skip.

On this host the instrumented and plain verification runs matched 24 script pairs, 76 stills, 20 E2S files and all 7,001 comparison rows. The probe report SHA-256 is `0278ff528a55c373b1cf91f8a344c3ffbcdd27233ff9280989729b103fd38115`. Private logs are in `.work/cov5.log` and `.work/plain5.log`. The matching reports are in `.work/ekd2/coverage-5ht4kazn` and `.work/ekd2/comparisons-t78n1dkn`. The logs point to each individual replay folder. The original installation was read in place and received no new files.

### Toolchain review

Pending the full save survey. The pcrecomp pin remains `c67cc094fe8264dc22783282f63ca9be243ff34b`. No fork changes have been published.
