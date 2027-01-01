# Adding a game

Use the [repository workflow](../AGENTS.md) and [build guide](build.md). Track test coverage including the save survey and the later pcrecomp review independently. Resume at the first unfinished check.

The normal exit condition is **Complete with retained evidence and a recorded reuse decision**. A working binary, a passing command and an intermediate coverage report each mark progress. Continue through both milestones unless the user explicitly narrows the task or requests a stop.

## 1. Identify the input

Choose an ID matching `[a-z0-9_]+`. Create `games/<id>/` with a package initializer declaring `TARGETS`, generator, CMakeLists, native code in `src/`, regression tests in `tests/`, English README, changelog and `docs/port.md`. Add an In progress row to the table, leaving unmeasured figures blank.

Use `common.windows.checked_file` and `image_kind` before applying offsets. Record hashes, code page, launch command, module order, resources, saves and updates. Reject OS/2 NE, non-i386 PE, PE32+ and unsupported revisions. Inspect dynamic loads, declared imports and prerequisite folders. Read installed files in place and unpack privately. Never run historical installers on the build host just to inspect them.

## 2. Generate sources

`build.py` discovers `games/*/generate.py`. Package initialization precedes bootstrapping. In `generate.py` supply `TARGET`, `generate(game, out)` and `package_assets(game, out)`. Write reproducible output only to the fresh staging directory. Keep title-specific facts in the game package. See [Port reference](port-reference.md).

- **Win16** — inspect the NE header and cross-references. Lift code-bearing DLLs before the EXE with `generate_ne`. Use the native code map and preserve PASCAL stack cleanup. Check ordinal imports, data exports, selector steps, stack, DGROUP, resources and far callbacks.
- **Win32** — inspect PE sections, imports and delay imports. Use `generate_pe` to catalog and lift one i386 image. For overlapping DLLs, resolve bases with pcrecomp's `tools/pe/rebase.py`, lift modules individually and combine their address spaces and import tables in the port.
- [Swordman](../games/swordman/docs/port.md#local-files-without-cd-2) shows how to validate a local-data branch before lifting. Check each original instruction and both branch destinations. Exercise the successful local path and a missing resource. Verify that the original disc routine has no hits and the host still reports real file failures.
- Account for generated abort stubs. Reproduce a missing dispatch in strict mode and confirm an instruction boundary in the original before adding a seed. Never hide a failure by returning arbitrary values.

## 3. Integrate the host

Add a CMake executable matching `TARGET`. Resolve files relative to the executable. Preserve guest paths and restrict writes to expected saves and configuration. Keep all game-derived builds and packages private.

Trace input from the host queue through the window procedure to the guest reader. Exercise a quick tap, a held key, two clicks, a modifier chord and focus loss. Verify ANSI text and input under the edition's code page.

Identify the main frame, child windows and owned popups. Check which windows the guest disables during a dialog and which close request ends the game. Trace hit-test points and window rectangles through host screen, guest screen and client coordinates, including the return path to the native default procedure. Apply scaling once per conversion.

Keep native pointers outside Win16 LPARAMs. If the guest handles positioning or sizing messages, translate the structures and copy its changes back. Verify the result with the [window regression checks](#window-regression-checks).

Compare menus, palette, sound effects, movies, file failures and disc changes with the original. Follow [media and packaging checks](packaged-platforms.md).

## 4. Verify and document

Implement `check(exe, game, work)` in `tests/smoke.py` and `tests/verify.py`. Verification includes essential smoke cases. Run `--self-test`, a clean `--test`, `--verify --coverage` and `--verify`. Test on new copies from `common.replay.directory`. Carry only intentional fixtures between cases.

### Reference and replay checks

Use [the pinned checkers](port-reference.md#differential-checks). Compare registers, defined flags, memory, control flow and API effects. Retry reference faults with valid inputs. Fail on empty results, missing comparisons or unexplained differences. Track known upstream divergences separately.

Choose a progress counter such as presents, virtual ticks or message polls. Bind inputs and checkpoints to it through `runtime/replay`. Virtualize clocks where needed. Avoid wall-time key delivery. Require explicit end, clean exit, meaningful checkpoints and no dispatch misses or application errors. Repeat from the same initial state. Inspect frames before adopting hashes and document fonts, locale, DPI and variable timers.

When a Win16 original runs under winevdm, expose the optional `--test --reference` path through `tests/reference.py`. Capture only the child process on a private desktop. Match dialog identities, client rectangles, palette, locale and input state. Reject empty frames and preserve numerical differences. Separate original comparisons from port-to-port replay checks. See [the setup](build.md#optional-civ2-playback-and-reference-tools).

### Window regression checks

Automate the applicable cases in the port's `--verify` suite and check any remaining interactions manually. Check the next user action after each transition. A screenshot can look correct while another window receives the input.

- **Stacking.** Overlap two windows and activate each in turn. Check which one is on top and which receives a click in the overlap. Sending a click directly to a chosen control bypasses window selection.
- **Modal dialogs.** Try a menu command on a disabled owner and verify that it cannot open a competing dialog. If the game allows nested dialogs, open and dismiss the inner one. In both cases check focus and use a button and a keyboard action in the original dialog.
- **Move and resize.** Move the frame away from the screen origin and repeat the same local hit tests. Include negative screen coordinates where possible. Check the title bar, client area, each edge and each corner. Drag the title and verify that only the position changes. Drag an edge or corner and check which sides move. A direct resize request alone skips hit testing.
- **Resize limits.** Grow and shrink in small steps, then request an oversized surface with other panels open. Check the resulting bounds, redraw and input. Watch for allocation failures and resource use that keeps growing across identical cycles. Derive limits from the port's layout and memory budget.
- **Close and exit.** Close a secondary window and continue playing. Request frame closure with a dialog open and during play. Where prompted, cancel and verify that play resumes, then confirm. For an accepted exit, check that the game's windows disappear and the process exits cleanly before the watchdog fires.

Run shutdown cases in a fresh process without a scripted `end` that terminates the game. Check that the final close or confirmation reached the game before accepting the exit status. Record these results separately from gameplay coverage. Note which checks used synthetic messages and which used physical input.

### Extend gameplay coverage

1. Group `uncovered.md` gaps by module and address. Trace each group to actions or state changes.
2. Start normally and load saves through the menus in fresh processes. Confirm the files read. Save again and compare restored state, input and outcomes. Check compatibility with the original when possible. Preserve checksums and references in prepared saves and document unusual states.
3. Exercise both sides of thresholds, rare events, alternate maps, scripts, callbacks, victory and loss. Vary saved prerequisites or serialized RNG state. Load a constructed save through normal menus in a fresh process with `prepared=True`. Keep the saved variation distinct from a direct call or a change to live state. Use `special=True` for the entire process if it invokes an extra entry, injects state or forces an outcome. This takes precedence over a prepared save. Retain failures and controls.
4. Rerun coverage after each batch. Update the table and notes from `summary.csv`. Continue even at 100% All tests. If discovery changes, compare module and address keys. Undiscovered targets have no counters.

### Prepared saves and special entries

Use [the Civ2 test cases](../games/civ2/tests/campaign.py) as an example. Prefer saves the original serializer wrote during this verification. Match the revision, byte length and precise fields before modifying an isolated copy. Carry only that save to the next run. Use a native dialog or its existing replay boundary and look for the expected load in the log. For boundary checks vary a single field below, at and above the threshold. Read back independent evidence such as the new owner, balance, arrival year or completed construction in a second save. Keep test files and evidence local. Add game-free invariants to `games/<id>/tests/test_*.py` for `--self-test`.

For a path needing a direct entry, validate the address and calling convention against a real caller in the lifted source. Give it one named event in a verification-only translation unit or header. Use the project's existing guest call mechanism with a fixed target and validated arguments. Check return status, register or stack restoration, the actual branch and an observable effect. Keep ordinary builds and the source-only release free of the entry implementation. Do not make a generic jump facility. Ctrl-based editor commands dispatched through the normal interface exercise live application code. Classify modified serialized input separately from those commands.

Read `contributions.csv` alongside `summary.csv`. The former adds ordinary runs, prepared saves, special entries and comparisons in sequence. Use `runs.csv` and `prepared-only.txt` or `special-only.txt` to audit the exact contribution of each group. Newly reached addresses are relative to preceding groups in this measurement.

### Completion checks

Use **Coverage status** in the table and notes. Keep **In progress** until all of the following pass on the same revision and host.

1. Require **100% All tests**. Every eligible module and entry must appear in the union of gameplay, special tests and successful independent comparisons. Compare integer counts in `summary.csv` and require an empty `untested.txt`. A rounded percentage, a finished save survey or a working ending cannot close a gap.
2. Declare only proven dead code in the port's `DEAD_BLOCKS`. List the exact module and address and document the proof against the checked revision, including indirect callers and data references. Unknown or hit exclusions fail. Keep conditional code, aliases, error handlers, runtime routines and unsupported paths eligible unless proven unreachable. Revisit the proof after changes to discovery, patches or the host.
3. Count a reference comparison only after the actual compiled entry runs from matching input through a checked boundary. Check the transfer, registers, defined flags and memory effects, including the stack. Keep per-entry inputs and results. An alias needs its own dispatch. Never count faulting, skipped, timed-out or mismatched cases, standalone instruction tests, or a label inferred from a sibling hit. See the [DOS Ports comparison workflow](https://github.com/soarqin/dos-recomp/blob/d0f7029aacbf7c3aba0fd41cc83c9d379fb357c0/docs/build.md#guest-block-coverage) and the [Swordman entry checks](../games/swordman/docs/coverage.md#compiled-entry-comparisons).
4. Finish the save survey, justifying remaining **gameplay** groups with representative addresses, preconditions, attempts and evidence that no practical normal route remains. Preserve the final inventory, bitmaps, scripts, reference results, saves, logs and checkpoints. Rerun without counters and compare outcomes. Document revisions, host, gameplay, special entries, comparisons, exclusions, union, gaps and untested platforms. Gameplay has no minimum percentage. Record the exact deficit and reopen coverage if any required evidence changes. If blocked, keep In progress and record the next reproducible action.

### Continuing after a failed check

Use the address list and failing logs to choose the next experiment. Supply missing register, object, stack or floating-point inputs, reproduce a difference with a small independent case, or drive another scenario from a fresh save. Recheck the original boundaries before changing discovery. Keep failures visible and continue independent cases while a specific path is blocked. A known next experiment that can run locally belongs in the current task.

If no authorized action remains, report the exact unmet condition, evidence from attempts and the missing dependency or decision. Resume there when it becomes available. Preserve the current status and keep the second milestone pending.

## 5. Review pcrecomp reuse

If Complete or its matching saved baseline is missing, return to section 4 and continue the verification loop. After reaching full test coverage, completing the save survey and retaining the baseline, inspect the whole port for emitted C rewrites, duplicate CPU operations, switch patterns, stack rules, dispatcher changes and seeds. Compare the pinned APIs and a related project. Record the candidate, evidence and owner even if nothing moves.

Use small game-free reproducers and negative cases for general rules. Keep shared desktop, release and replay policy here and application facts in the port. Follow [Maintaining the pin](build.md#maintaining-the-pin) for toolchain work, then rerun both verification modes. Publish the separate toolchain commit on the dedicated Windows branch of the fork and pin it only after verifying that a clean checkout can retrieve it. Record the exact comparison and reopen the survey if the inventory or coverage changes.

### Compare a Civ2 handoff

Run the following with the managed Python after obtaining the three complete pairs of logs on the same Windows host. Replace the paths with the actual measurement names. The first pair belongs to the accepted baseline, the second to local changes in the dependency and the third to the published pin. A nonzero exit at any step fails the comparison.

```powershell
$python = ".work\tools\windows-x86_64\venv\Scripts\python.exe"
$root = ".work\civ2"
& $python games/civ2/tests/compare_runs.py "$root/complete-cov.log" "$root/complete-reg.log"
& $python games/civ2/tests/compare_runs.py "$root/candidate-cov.log" "$root/candidate-reg.log"
& $python -m games.civ2.tests.parity "$root/complete-cov.log" "$root/candidate-cov.log"
& $python games/civ2/tests/compare_runs.py "$root/pinned-cov.log" "$root/pinned-reg.log"
& $python -m games.civ2.tests.parity "$root/complete-cov.log" "$root/pinned-cov.log"
```

[The parity check](../games/civ2/tests/parity.py) compares the ordered inventory, aggregate reports, individual run classifications, scripts, complete bitmaps, differential sample sizes, frames and state files. [The campaign audit](../games/civ2/docs/port.md#reproducing-a-coverage-audit) also checks the hit trace and that every prepared save was actually selected. Preserve both reports. A changed inventory needs a separate address-based delta and a new review.

## Final report

Confirm both milestones against the retained evidence. State the build location, host, revision, hits and denominator, gameplay and union percentages, coverage status, save evidence link and reuse outcome. If a genuine external blocker prevents completion, identify the outstanding work and the next concrete case under the conditions above.
