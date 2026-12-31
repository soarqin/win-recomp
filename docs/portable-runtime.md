# A shared runtime for statically recompiled Windows games

Design and implementation status for Win16 NE and x86 PE32. The first
client is [Civ2 on Linux x86-64](../games/civ2/docs/port.md#linux-x86-64).
The [platform table](packaged-platforms.md) lists the enabled targets.

## Implemented boundary

The [shared desktop](../common/desktop/desktop.cmake) is a native C library.
The existing Win16 host still handles segment conversion and callbacks.
The library implements the subset of USER, GDI and host services that this
client needs, using the C declarations from Wine. Its window tree and
per-window backing stores work with or without a physical display. The
[device interface](../common/desktop/desktop.h) separates rectangles, pixels
and input from SDL's window and renderer. The Linux implementation uses
POSIX files and clocks, SDL2 audio, SDL2_ttf and Fontconfig.

The pinned PE32 HLE still depends on its own register file and process
memory. The first NE client shares the pinned Win16 host with Windows.
It does not yet share the PE32 window manager. A second game, PE32 binding,
mobile lifecycle and a Windows comparison switch remain design work.

## Decision

Translate each supported game revision to C once per set of inputs. Compile
that C for each target CPU and operating system. Implement Windows window
behavior in a shared library. Have one host window or application surface
display the composed Windows desktop. Even a game with dozens of child
windows can then run on a phone with one surface.

Keep native Windows builds as the reference while the portable path matures.
Make the portable path selectable on Windows for comparison on the same
machine. Do not require a Windows installation, Wine process, x86 emulator
or runtime code generation to play on another system.

| Change | Work once | Work that repeats |
| --- | --- | --- |
| Another game using known services | Verify its revision, lift, resources, callbacks, saves and exceptions | Compile and replay representative cases on each enabled target |
| Newly encountered Windows behavior | Implement and test the service for every game that uses it | Check affected games and target capabilities |
| Another host | Connect display, input, audio, storage, lifecycle and packaging | Build the games, check saves and exercise physical devices |
| A new guest executable format or CPU | Provide its loader, translator and calling conventions | Validate the new interface to the same services |

The aim is to make implementation work mostly additive. The verification
matrix still contains game and platform pairs. A new codec, a game-specific
DLL, self-modifying code, CPU exceptions or a new graphics API can still
block an individual game. PE32+ remains outside the current scope.

## Boundaries

```text
  checked NE modules                  checked PE32 image
         |                                    |
  generate_ne + NE link                generate_pe + dispatch
         |                                    |
  static C + private image             static C + private image
         |                                    |
  Win16 import and callback ABI        Win32 import and callback ABI
         +------------------+-----------------+
                            |
         Windows services shared by both ABIs
      USER / GDI / WinG / files / timers / audio
                            |
           composed pixels and device events
                            |
        SDL display, input and audio or headless
           + platform storage and lifecycle
```

The game adapter plugs into the loader and guest calls. It has no device
event loop. A platform module must work without linking a game. A portable
game adapter must compile without including a platform SDK. Keep the
existing Windows-only adapters available during migration.

| Owner | Responsibilities |
| --- | --- |
| pcrecomp Windows fork | Translation, guest memory, calling conventions, reusable Windows services, device-independent window state and drawing operations |
| Windows Ports | Build selection, asset staging, service requirements, presenter settings, platform entry points, lifecycle, storage policy, replay and release checks |
| Each game under `games/<id>/` | Hashes, module order, seeds, private layouts, code page, application callbacks, service overrides, verification cases and expected results |

### Separate the two guest ABIs

Use the existing [NE](../common/translate.py) and [PE32](../common/translate32.py)
generators. Both can call the same C routines after decoding their arguments.
For example, a window move takes an internal window ID, a signed rectangle,
a stacking request and flags. The service receives no raw guest pointer.

* Win16 maps 16-bit handles, validates selector and offset ranges, handles
  far PASCAL calls and restores the interrupted CPU and callback stack.
  Preserve the relevant module data segment and nested cleanup state.
* PE32 maps 32-bit guest addresses, decodes stack arguments and preserves
  the calling convention of each import and callback. Use the established
  based-memory helpers on 64-bit hosts.
* Both adapters convert pointer-bearing messages to typed values. For
  synchronous calls such as `WM_WINDOWPOSCHANGING`, allocate a guest record
  for that call, copy back permitted changes, then release the record.
  Nested calls have independent frames. Queue owned values for deferred
  events. Never copy a host pointer into a guest message.
* The window owner invokes guest code. A device callback queues input or a
  completion. A synchronous guest `SendMessage` can re-enter the owner
  immediately. Recheck the window identity when it returns, since the
  handler may have destroyed or replaced the window.

### Use the pinned implementation

At [the current pin](../cmake/pcrecomp.rev), `runtime/win32hle/user32.c`
already implements window classes, hierarchy, activation, capture, messages,
timers, control state and stacking. Its import wrappers read PE32 registers
and its procedure dispatch calls `hle_call_guest`. The Win16 host in
`runtime/win16/host/win32_backend.c` calls the native Windows API and uses
`recomp_call_guest` for far procedures. The latter cannot call a PE32 import
wrapper directly.

Start with the existing C entry points such as `hle_create_window`,
`hle_window_at` and `hle_send`. Separate their dependence on PE32 memory,
procedure calls and the thread pump in small steps. Keep the existing PE32
wrappers as clients. Factor out one operation and its tests at a time. Do
not allocate a fictitious PE32 address space and stack to host a Win16 game.
Avoid a second implementation of USER for each platform.

| Current behavior at the pin | Needed for Civ2 and later ports |
| --- | --- |
| `gdidc.c` and `user32.c` route window DCs and `BeginPaint` to a shared window surface | Track each window's local origin, visible region, invalid region and backing pixels. Keep independent memory DCs and selected objects |
| `SetWindowPos` changes order and geometry directly | Let the guest adjust positioning and tracking bounds before committing a move. Check for destruction during callbacks |
| Standard controls have state. `TrackPopupMenu` returns no selection | Draw controls and menus, navigate with mouse and keyboard, notify the owner and restore focus |
| The NE host already has WinG surfaces, palette handling and DC ownership | Reuse indexed pixels and palette rules. Convert to display colors when composing. Preserve palette changes without requiring a new bitmap |
| The presenter has shortcuts for display options | Let games reserve keys. The [Civ2 suite](../games/civ2/tests/verify.py) needs F1 through F12 |

No pin or fork change is part of this proposal. Keep the prototype local,
preserve the Windows baseline and follow [the reuse review](adding-a-game.md#5-review-pcrecomp-reuse)
and [pin procedure](build.md#maintaining-the-pin) for a shared extraction.
Use game-free fixtures and verify both guest paths before adopting a new pin.

## The portable desktop

1. Maintain one logical desktop in guest coordinates. Keep parent/child
   relationships separate from popup ownership. Use one stacking order for
   painting and hit testing. Disabled owners cannot steal input from a modal
   dialog. Closing the outer host requests a guest close, which the game can
   cancel.
2. Convert physical coordinates through the inverse display transform, then
   apply capture, modal restrictions, hit testing and focus. Account for
   black bars, high DPI and signed coordinates. Translate keyboard and text
   input separately. Map a primary touch to a pointer, release capture on
   cancellation and offer secondary click and keyboard actions on touch
   devices. Keep game shortcuts configurable.
3. For a panel drag, ask its guest procedure for `WM_NCHITTEST`. Track the
   pointer, apply the guest's minimum and maximum sizes, send the proposed
   position, then commit and invalidate the affected regions. Repaint
   exposed siblings. Test the next click in the overlap. Civ2's own memory
   budget and exit decision stay in [its adapter](../games/civ2/src/backend.c).
4. Keep GDI text measurement and rendering on the same font and layout
   path. Preserve byte counts and selection boundaries in the guest code
   page. Start with CP936 for Civ2 and CP950 for EKD2. Record font, size,
   DPI and fallback decisions for comparisons. Compare unscaled guest
   surfaces before presentation.
5. Composite into a bounded framebuffer. A single presenter owns event
   polling, scaling and output. Start with the pinned SDL2 presentation
   code on Linux. Use a memory sink for deterministic replay. Keep SDL
   types and reserved keys out of the guest interface so another presenter
   can be used without changing game code.

### Platform integration

The host supplies a monotonic clock, input events, a frame sink, an audio
sink, storage roots and lifecycle notifications. A host event contains
values such as pointer ID, coordinates, buttons, key, text or focus.
Returning a frame must declare its dimensions, format, stride and lifetime.
For mobile, keep the platform event loop responsive while guest code is
busy or waiting in a nested dialog. Dispatch guest callbacks on the guest
owner thread only. Limit outstanding frames and preserve input order.

| Target | Remaining integration after the shared desktop works |
| --- | --- |
| Linux and macOS | Desktop window, file selection, font discovery, writable user data, focus, resize and packaging |
| Android | Application surface, document import, app-private storage, touch and soft keyboard, background and surface recreation |
| iOS | Application scene, document import, sandboxed saves, safe areas, touch and soft keyboard, interruptions, signing and device tests |
| Headless tests | Scripted input, controlled time, offscreen frame capture and isolated storage |

Keep the original installation read-only. Resolve guest paths under a
validated data root and write profiles and saves to a separate per-game
directory. Reject ambiguous case matches, traversal and links escaping the
roots. Keep scenario-relative resources and save directories. On suspension,
stop input, release held keys, pause timers and audio, and flush completed
writes. Recreate display resources from the guest surfaces on resume. A
surface loss must not restart the game. Process termination still needs an
actual game save.

## Workflow for the next game

1. Validate the original and generate the static lift. Key reuse on the
   input hashes, toolchain revision, generator, seeds, overrides and options
   affecting generated code. Keep generated files private. Compile separate
   objects for each target and instrumentation mode.
2. Generate a service inventory beside the entry inventory. Record module,
   name or ordinal, ABI, argument cleanup, provider and tests. Add runtime
   lookups and callback requirements observed in traces. Static imports
   alone miss Civ2's dynamically resolved WinG procedures.
3. Bind common services by default and declare title-specific overrides
   explicitly. Report missing functions, partial behavior and the first
   reproducible caller. A matching symbol or a stub is insufficient evidence
   of working behavior. Treat an exercised placeholder as a failed test.
4. Build from the same game description and select the host at link time.
   Enable a target in the builder after its required services and replay
   checks pass. Keep separate records of source generation, compilation,
   headless execution, interactive verification and packaging.
5. Retain the [coverage rules](build.md#coverage). A verified game on Windows
   still needs a separate platform result. Run the full suite on the
   reference host after shared behavior changes. On each additional target,
   replay distinct menu-loaded saves, exercise the affected window path and
   document skipped devices, media and scenarios.

## Implementation milestones

The two Civ2 milestones below have passed on WSL. The initial
[standalone fixture](../common/tests/desktop.c) exercises the shared
library without guest code. Matching NE and PE32 fixtures still require
a PE32 client.

| Milestone | Acceptance evidence |
| --- | --- |
| Shared window logic | Run a game-free NE and PE32 fixture against the same window operations. Compare focus, overlap clicks, captured drags, nested modal cancellation, timer delivery and destruction. Verify callback stack balance and stale handle rejection |
| Civ2 on Linux x86-64 | Build a native ELF in WSL. Run the existing [four startup checkpoints](../games/civ2/tests/smoke.py) headlessly and through a visible WSLg window. Check Chinese labels, menu clicks and keyboard focus |
| Civ2 windows and saves | Exercise the [window regressions](../games/civ2/tests/windows.h) and real pointer routing. Load the tutorial, save, reload, open a city, then load and restore a distinct scenario such as WWII. Check frame close, cancel and accepted exit without a scripted end |
| Second NE game | Use [EKD2](../games/ekd2/src/backend.c) to test CP950 menus, a modal choice and a battle save. Require no game-specific conditions in the presenter |
| PE32 reuse | Use [Swordman](../games/swordman/src/window.c) to test its 320 × 200 16-bit DIB, keyboard, timers and a battle save through the same platform interface. Preserve its PE32 memory and callback checks |
| Additional platforms | Run the same window fixture and selected saves on macOS, Android and iOS. Verify keyboard or touch, audio interruption, storage and resume on each target |

### Feasibility checks on the current checkout

Ubuntu 24.04 x86-64 under WSL 2, pcrecomp
`c67cc094fe8264dc22783282f63ca9be243ff34b`. Generating the Chinese Civ2
2.7.8l revision with `--game` and `--generate-only` produced the same memory
image as the local Windows build. The ordered inventory and import header
also matched after line-ending normalization. The 36,297 entries comprise
764 SMEDSNET, 351 CALLBACK and 35,182 CIV2 entries. The 260 static import
declarations include 117 USER and 34 GDI declarations.

All 25 pinned `runtime/win32hle/build_selftests.sh` tests passed with
`HLE_BASED=1` and SDL dummy drivers. These are synthetic Win32 tests.
The [Windows coverage and save baseline](../games/civ2/docs/port.md#current-measurement)
remains separate from the [Linux game results](../games/civ2/docs/port.md#linux-x86-64).
