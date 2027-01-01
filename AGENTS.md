# Working on Windows Ports

- Treat a first static compilation request as a new port. Follow [Adding a game](docs/adding-a-game.md) through full test coverage and save-based verification on the current host and the subsequent [pcrecomp review](docs/adding-a-game.md#5-review-pcrecomp-reuse). Track both tasks independently. For an existing port, follow [Build](docs/build.md).
- Players supply their own original installation. Neither Git history nor releases may contain game data, installers, runtime DLLs, memory images, generated C, executables or private evidence. Use the pinned checkout under `.work/`. Never index a repository on behalf of its owner.
- Require `--game` for real builds. Read originals in place, check SHA-256 before using offsets, and test on disposable copies. Install only when explicitly requested. Execution must use the static lift. Limit emulation to extraction and comparison.
- Keep game-specific code, tests and notes in `games/<id>/`. Write English docs. Use Description, Build, CREDIT and LICENSE in READMEs and link the changelog, root README and port notes.

## Coverage workflow

Keep the port task open through two independent milestones. First obtain **Complete** and retain its matching evidence. Then perform and document the pcrecomp reuse review, including a decision when nothing moves. Report intermediate measurements as progress and continue to the next runnable case in the same task. An existing In progress port resumes at its first unmet check.

Read the [game table](README.md) and the latest notes first. Skip Complete games unless requested, affected by the change, or still awaiting their review. Run `--verify --coverage`, group gaps by module and entry, then add real inputs and fresh menu-loaded saves. Rerun and update the notes after each batch, even at 100% All tests. Require exact All tests union equality with the eligible inventory and the save and repeatability checks for Complete. Exclude only proven dead entries with address-level evidence. A gameplay gap alone never justifies exclusion. Separate special entries and function comparisons from gameplay. Follow the [completion checks](docs/adding-a-game.md#completion-checks). When blocked, keep In progress and identify the next reproducible case.

Treat a failed input, mismatch, incomplete survey or unfinished review as work to investigate. Retry valid inputs, isolate failures and finish independent cases. Pause only on an explicit user stop or when no authorized action can advance the remaining checks. Record the specific dependency, attempts, evidence and what must change to resume. The review prerequisite only gates the review.

On other platforms, when requested, replay a small sample of host-verified saves from distinct scenarios. Include the path most affected by the change. Document untested cases and targets.

## Ownership and handoff

Keep offsets, hashes, patches, application callbacks, proprietary file layouts and exceptions with the port. Share host policy and the builder here. The toolchain belongs on the dedicated `soarqin/pcrecomp:win-recomp` fork branch. Create the branch from the current official `sp00nznet/pcrecomp:main` tip once. Do not derive it from the DOS branch or rewrite published history. Keep changes local through verification. Only fix a blocking toolchain bug early with a synthetic reproducer. Only after coverage is Complete and its matching evidence is retained, review the full generator, emitted C edits, CPU helpers, dispatcher and seeds for general rules. Compare with the pinned API and a related port. Record evidence and ownership even if nothing moves. Test any extraction before updating the pin. See [Maintaining the pin](docs/build.md#maintaining-the-pin).

Report the host, game revision, hit counts and denominator, gameplay and union percentages, coverage status, save evidence, link to notes, outstanding blockers and reuse decision.

<!-- CODEGRAPH_START -->
## CodeGraph

In a repository with a root `.codegraph/`, use `codegraph_explore` or `codegraph explore "<question>"` before searching for or reading code. Otherwise skip CodeGraph entirely. Indexing is the user's decision.
<!-- CODEGRAPH_END -->
