# Changelog

## [Unreleased]

- Run the static Chinese NE translation on Linux x86-64. Test window stacking, pointer drags, modal focus, exit and save reloads in Ubuntu under WSL 2. See [Linux results and limitations](docs/port.md#linux-x86-64).

- Compare each compiled NE entry with the relocated x86 path. Check dispatch, register and memory effects, return frames and the x87 control word. Retain per-entry results for both verification builds.
- Recognize Borland exception and type records before lifting. Preserve the control word in the original conversion routines.
- Restore focus after closing aerial views and clear inherited keyboard modifiers on private replay desktops.

- Keep dialogs above their owner and block menu commands while Civ2 disables the frame. Closing the frame now dismisses setup dialogs or asks for confirmation during play.
- Restore panel dragging and edge resizing after the frame moves. Honor the game's panel stacking and minimum sizes, and reserve reusable WinG space for resizing.

- Use the fork’s logical palettes, USER rectangles, window scrolling, DC tracking and opt-in custom controls. Keep the application-specific translators local.

- Verify 37 nested scenario save and reload pairs, 11 standalone maps, custom worlds, settlement orders, city views, a constructed conquest and two controlled event actions.
- Audit 142 independent processes and compare coverage per entry and replay across toolchain revisions.

- Exercise Civilopedia, all eight editors, new diplomatic responses, the 200-shield production threshold, research, spacecraft construction and arrival, and a separate direct preview.
- Schedule the two blinking UI timers by replay progress in verification builds. Add coverage auditing and isolated reruns of saved cases.
- Bridge the original list and combo controls to native Windows widgets. Verify event creation and cancellation.
- Add a WWII save/reload with the full advisor survey and prepared Kyoto mission variants.

- Validate relocation tables and remove fourteen false code entries and two spurious call targets.
- Support original PCM sound effects, data-disc selection and Indeo AVI playback with an optional local FFmpeg decoder.
- Compare thirteen startup and world-setup windows against the original and check city production, research, advisors, government changes, wars, treaties, ranking and scenario resources.

- Lift the Chinese Win16 executable, networking library and timer callbacks. Read WinG and Video for Windows exports from the supplied prerequisites.
- Translate native menu messages, recycle WinG resources and bridge the file chooser and save writer.
- Exercise the Chinese menu, world setup, tutorial, save and reload, and founding the first city on a private test desktop.
