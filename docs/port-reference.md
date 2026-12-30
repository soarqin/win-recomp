# Port reference

The pinned [pcrecomp checkout](../cmake/pcrecomp.rev) lives in `.work/deps/pcrecomp`. Read its [NE guide](https://github.com/soarqin/pcrecomp/blob/c67cc094fe8264dc22783282f63ca9be243ff34b/tools/ne/README.md), [test recipes](https://github.com/soarqin/pcrecomp/blob/c67cc094fe8264dc22783282f63ca9be243ff34b/README.md) and [publication guidance](https://github.com/soarqin/pcrecomp/blob/c67cc094fe8264dc22783282f63ca9be243ff34b/docs/PUBLISHING.md).

## Win16 NE

Use `tools/ne/ne_parse.py`, `ne_decode.py --summary` and `ne_xref.py --imports`. `common.translate.generate_ne` calls `ne_link.py` for relocations, call dispatch, C bodies, a flat data image, prototypes and stubs. Use `seeds={"MODULE": {"1": ["0x1234"]}}` for verified local addresses. Investigate failed library loads and export lookups before using `tools/ne/seed_misses.py`. Never seed selector zero. Use `bpguard.py` to isolate BP, DS or SP corruption.

Match `selector_step` in the generator and `RecompGame`. Distinguish code DLLs from resource-only DLLs. A far PASCAL shim consumes the four-byte return address and the precise argument size. Check Wine prototypes and RETF sizes in supplied binaries. Assess every reached stub even when it leaves the stack intact.

`add_win16_port(target sources...)` builds the segments and core host. Supply a `RecompGame` and the Win32 backend and Win16 implementation translation units. Use the files in `runtime/win16/host` or adapters including them, as in [Civ2](../games/civ2/CMakeLists.txt). The Win16 host uses Windows USER and GDI. Shared replay parsing needs a progress hook. Civ2 hooks PeekMessage and isolates test windows on a separate desktop.

The Windows fork implements `USER_UNIONRECT`, `USER_SCROLLWINDOW` and `USER_RELEASEDC` in the host. The last tracks the owner of a redirected screen DC. Its logical palettes have a reserved range of 16 live handles. Deleting a palette makes the slot reusable. Nearest-index lookup uses the declared entries. Do not duplicate those handlers in a port. The default host still provides native controls. Set `RecompGame.custom_controls` only for a port that registers its own control classes and message translators. Test callback ownership and the exact guest stack cleanup.

## Win32 PE32

`common.translate32.generate_pe` runs `tools/disasm/disasm32.py`, then `drive32.lift_image`. It rejects failed lifts, writes a sorted dispatch table, declares the functions and emits `winport_entry()`. `add_win32_port(target sources...)` compiles these with pcrecomp's generated-source helper and local registers, excluding the optional part-DLL table. `WIN_COVERAGE` enables first-hit logging through `RECOMP_TRACE`. The current helper handles one image and assumes serialized guest execution.

A game host must provide registers, address mapping, stack, imports, thread initialization, callbacks and the entry ABI. Check relocation, BSS, IAT, stdcall versus cdecl, TLS and exception paths. Evaluate `runtime/native32` on Windows and `runtime/win32hle` with SDL2 on Unix. The [fixture host](../common/tests/pe_host.c) checks result, stack and table with no imports or graphics. A real Win32 game remains to be ported.

## Differential checks

- `--self-test` builds [an i386 PE fixture](../common/tests/pe_fixture.py), compiles and executes its static translation and checks the VA trace. `tools/lift/difftest.py --self-check` runs a correct function and a deliberately incorrect variant. The instruction suite compares lifted C with Unicorn. [The wrappers](../common/tests/differential.py) use Zig with signed wraparound, relaxed aliasing and native floating-point math. `-fno-math-errno` avoids a CRT square-root NaN sign difference. The generated code assumes x86 arithmetic, so its differential compiler disables Zig's default undefined-behavior traps.
- For PE games call `compare_pe(image, generated / "src", addresses, work)` with real VAs, fixed cases and seed. To compare different lifts, retain the previous tree and run `difftest.py --pe IMAGE --gen NEW --old OLD --changed --cases 200 --seed 1`. Check each requested address produced comparisons. This mode stops at callees and imports.
- For Win16 use `compare_ne(path, segment, work)` for `difftest16.py --ne IMAGE --seg N --vectors 2`. The checker uses flat test memory. Test segmented calls, relocation effects and API contracts in the application itself.
- `--verify` builds `runtime/recomp16/cpu_selftest.c`, `runtime/recomp32/mmx_selftest.c` and `runtime/replay/replay.c` with `REPLAY_SELFTEST` and assertions enabled for replay. Compare visible outcomes and saves separately from CPU checks.
