# LDE3 pcrecomp review

[Coverage and saves](port.md#coverage) · [Port README](../README.md) · [Maintaining the pin](../../../docs/build.md#maintaining-the-pin)

## Decision

Keep [the current Windows pin](../../../cmake/pcrecomp.rev). The review followed the Complete audit for the GBK 1.0.5 release on Windows 11 x64. The local `soarqin/pcrecomp:win-recomp` checkout was clean at `c67cc094fe8264dc22783282f63ca9be243ff34b`, with parent `a21419f672449b719a658c2edcc6c2bac198eaab`. No dependency edit, extraction, publication or pin change was needed.

## Direct comparison

The retained pair contains 11 measured and 11 ordinary executions, 3,299 gameplay keys and 23,854 independent entry results in each verification mode. Starting again from the checked EXE, the review reapplied the four media branches, compared the result with the retained PE, then called `tools/lift/drive32.py::lift_image` directly with the filtered catalog and the same 52 extra addresses.

All 60 generated C chunks and `recomp_part.c` matched the accepted files byte for byte. The returned list, declarations, single-image dispatch table and ordered coverage inventory agreed at every address. The inventory SHA-256 was `20b7ccfcdab2ca145d9ac07821db9d595697ea44d70e8f4c54ba98c2709e3a02`. The lift reported 15,964 bodies, 7,890 aliases, 113 catch records, zero added targets beyond the catalog and supplied addresses, zero errors, zero missing terminators and no unimplemented instructions. A scan found zero abort stubs and 16 explicit trap sites. These traps match the INT 6 comparisons in the [entry checks](port.md#entry-comparisons). The private review log records the individual digests.

## Candidates and ownership

| Candidate | Evidence and decision |
| --- | --- |
| Media and generated C | [LDE3](../generate.py) and [Swordman](../../swordman/generate.py) both check a specific PE revision and change media branches before calling [the shared PE generator](../../../common/translate32.py). The byte patterns, destinations and resource layouts differ. Keep them in the ports. LDE3 has no post-lift body rewrite. The MSVC optimization exception for the chunk containing 0x4ECBE0 is a local build setting. |
| Switches, calls and aliases | The pinned lifter emits the 0x5214AF indexed transfer as a read from 0x521564 followed by its local jump dispatcher. The test-only owner scanner adds the checked instruction address because that expression has no VA comment. No switch arm was injected. Keep switch lowering, precise carry, return conventions and alias dispatch in pcrecomp. Windows Ports supplies the table wrapper and first-hit accounting. |
| CPU and stack | At 0x509110 and 0x509118 the guest calls a stack buffer from 0x5090D0. The [host](../src/host.c) verifies the probe and uses the existing `CPUID_impl` in `runtime/recomp32/recomp_types.h`. The one four-byte ESP adjustment consumes the return slot pushed by `RECOMP_ICALL`. This is the sole manual guest lookup. Swordman's lookup has no override. No new stack convention, MMX arithmetic or x87 implementation belongs in either port. |
| Discovery | Keep the six proven false starts local. [Sango II](../../sango2/generate.py) has a different invalid MOV interior. A blanket ban on interior targets would discard real entry aliases. A PUSH followed by a call can supply ordinary data, as in the adjacent website commands. It does not establish a general callback registration rule. Keep the six destructor addresses and the website handler tied to their verified call sites. |
| Structured exceptions | The pinned exception readers already identify the 30 missing cleanup addresses and 15 resume addresses. Details below. Keep the explicit inventory choices with the port. The current evidence gives no reason to change the default callable surface for every PE. |
| Entry comparison | [Swordman](../../swordman/docs/port.md#toolchain-review) uses the same trace and comparison boundary. The [Python checker](../../../common/tests/pe_entries.py) and [C probe](../../../common/tests/pe_probe.c) own the larger private mapping, full stack, opt-in MMX lane packets and trap checks. They are verifier facilities. The accepted input states, explicit interrupt sites, five exceptional floating-point values and stack transfer addresses belong to the [LDE3 verifier](../tests/entries.py). |
| Host and I/O | pcrecomp already provides native32 mapping, code pages, import redirection, registry files, guest callbacks, local unwind and private desktops. LDE3 binds 420 native and 45 redirected IAT slots, zero unresolved. Swordman instead uses based memory and 136 self-addressed slots. Windows Ports owns target selection, MSVC build integration and evidence reporting. Keep LDE3's profile, world timestamps, menu actions, ending templates and offline restrictions with the application. |

## Exception discovery controls

At this pin `tools/disasm/disasm32.py::eh_entries` returns 7,811 C++ targets. The scan marks existing candidates as aliases. The retained catalog contains 7,781 of them. The remaining 30 match the checked cleanup list exactly. In contrast, `seh_entries` identifies 32 filters or finally entries already in the catalog and separately records 15 resume addresses. `drive32.py` associates those resume points with their parent frames. The extra keys expose them as aliases for independent verification. For example, 0x583EC8 dispatches via 0x583E82.

Synthetic FuncInfo records confirmed that the reader accepted an in-range action, ignored an out-of-range action and rejected invalid magic. A separate synthetic scope table distinguished the filter, finally and resume targets and rejected an invalid enclosing level. These controls test existing readers. They do not justify promoting all resume labels or heuristic pointer matches to standalone functions. A future change to the catalog should compare exact per-module keys and rerun both modes before reconsidering the pin.
