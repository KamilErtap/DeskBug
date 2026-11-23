# DeskBug

A quiet desktop companion for Windows 10/11. Raise Webby among your desktop icons, watch delicate silk connections grow, and give your spider a little care through the system tray.

## Run (PowerShell)

Python 3.11 or newer and an interactive Windows desktop are required. Development was verified with Python 3.14 and PySide6 6.12.0.

```powershell
cd C:\Users\kerta\OneDrive\Desktop\DeskBug
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

If the virtual environment already exists, skip its creation. Click the DeskBug tray icon (it may be inside the hidden-icons menu) to visit Webby. Feed and Pet restore needs; Rest sends Webby home to recover energy over time. When no home is available Webby rests in place. Automatic sleep starts at low energy and ends at 60 energy. Close the panel to keep Webby running. Choose **Quit DeskBug** in the tray menu, or hold **Ctrl+Alt+Q**, to exit.

The panel offers Desktop Mode (default), Overlay Mode, animation pace (50–150%), pet visibility, and silk/nest visibility. Hiding Webby hides the complete overlay, while simulation and care continue. Pace changes movement and walking animation; needs and sleep recovery keep their normal timing. Stats use brief eased transitions.

## Local data and privacy

Existing `%LOCALAPPDATA%\DeskBug\pet_data.json`, `progress.json`, and `home.json` formats are preserved. `settings.json` stores preferences. Saves use temporary files followed by atomic replacement. Invalid fields fall back to safe defaults; read/write failures are logged. Back up this folder before development. A missing home icon does not overwrite its saved name; it is restored when the icon returns. Web connections remain session-only, as in the prototype.

Rotating diagnostics live in `deskbug.log` in the same directory (512 KiB, two backups). There is no telemetry, network feature, or gameplay access to desktop file contents. Windows Explorer controls are inspected for icon labels and positions only; files are never opened, moved, renamed, or deleted.

## Architecture and development

- `main.py`: overlay, behavior orchestration, screen lifecycle, tray wiring and shutdown. Importing it does not launch the application.
- `behavior.py`: deterministic movement, heading interpolation and stable web keys.
- `state.py`: UI-independent needs and validated preferences.
- `progression.py`: XP, evolution unlocks, and compatible progression saves.
- `evolution.py`: shared stage profiles and future specialization definitions.
- `animation.py`: elapsed-time pose blending, stage morphing, and action priorities (no Qt, timers, or I/O).
- `persistence.py`: atomic JSON access and bounded rotating logs.
- `desktop_icons.py`: read-only Windows Explorer integration.
- `desktop_layer.py`: native desktop-host discovery and own-window Z-order, mode lifecycle and retry.
- `webs.py`: bounded web construction, duplicate detection, and XP rewards.
- `graphics.py`: procedural spider, silk and nest painting.
- `pet_panel.py`: compact management panel and tray.

No new runtime dependency was added. Prefer small changes and keep simulation calculations independent of Qt where practical. Do not run development tests against real pet saves.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q main.py pet_panel.py desktop_icons.py graphics.py behavior.py webs.py state.py progression.py persistence.py evolution.py animation.py desktop_layer.py
```

Tests isolate saves in temporary directories and use Qt's offscreen platform with mocked desktop icons. They cover progression, malformed saves, settings validation, movement bounds, needs, sleep recovery, duplicate webs, icon removal/rebinding, and rendering. Offscreen rendering may need an explicitly registered system font because the offscreen Windows backend does not discover fonts in some environments.

## Windows verification checklist and limits

The overlay intentionally stays on the **primary monitor**, preserving the prototype's tested coordinate conversion: physical Explorer coordinates / primary-screen device-pixel ratio, minus overlay origin. It refreshes icon positions every minute and on display changes, rebinds surviving webs by icon name, and removes connections whose icons disappeared. Empty desktops remain playable. Background needs run once a minute; resting or hidden simulation runs at a lower timer frequency.

Verify on a real Windows 10/11 desktop before release:

1. At 100%, 125%, and 150% scaling, check icon-center alignment and nest placement. `python coordinate_test.py` remains the interactive coordinate diagnostic.
2. Confirm clicks pass through Webby and webs, Overlay Mode stays above ordinary windows, and cursor avoidance remains comfortable.
3. Move/remove/restore desktop icons; wait a minute. Confirm surviving silk moves and the saved home returns without modifying any files.
4. Change primary monitor, scaling and taskbar work area; disconnect/reconnect a display. Secondary-monitor roaming and mixed-DPI cross-monitor travel are not implemented.
5. Exercise tray open/close, every setting, automatic and requested sleep, restart persistence, tray Quit, Ctrl+C, and Ctrl+Alt+Q.
6. Measure CPU while moving, sleeping and hidden on target hardware. Full-overlay painting and synchronous Explorer scans can become costly on unusually large desktops; Explorer responsiveness is outside the app's control.

Offscreen tests cannot verify native click-through, Explorer coordinates, real tray behavior, global key polling, monitor hotplug, or perceived motion quality. Fullscreen exclusive games and secure desktops may cover the overlay. A second simultaneous DeskBug instance is not supported; avoid running two processes against the same saves.


## Phase 2: character and evolution

Work branch: `feature/evolution-system`. No additional dependencies.

| Stage | Levels | Character |
| --- | --- | --- |
| Baby | 1–4 | Rounded body, short legs, large eyes, rose-lavender accents, quick little steps and turns |
| Juvenile | 5–9 | Longer abdomen and legs, emerging secondary eyes, violet accents, brisk exploration |
| Adult | 10+ | Fuller elongated abdomen, longer sweeping legs, smaller primary and visible secondary eyes, muted slate accents, measured gait and turns |

Webby keeps the same face, blush and dorsal mark across stages. Body dimensions and accents blend when crossing a threshold. The panel shows the current stage and XP-weighted progress toward the next stage, alongside the existing per-level XP bar. Adult growth is a finished stage; XP and levels continue afterward.

The reusable `CharacterAnimation` controller accepts elapsed seconds from a monotonic clock. It blends breathing, alternating diagonal walking legs, fright, curled sleeping legs, waking stretches, eating motions and a restrained level-up celebration. Eating, waking and celebrating briefly pause travel. Cursor avoidance can interrupt them. Sleep and fright defer celebration until Webby is safe and awake. Feeding a sleeping spider restores nourishment without waking it or playing an eating pose. Animation pace scales pose timing; needs and sleep recovery retain Phase 1 timing. Stage-specific movement extends the existing movement system.

No additional recurring timer was introduced. Normal movement uses the existing 30 ms timer; resting, sleeping and hidden states retain the 120 ms interval. Visible one-shot actions use 30 ms for smooth motion. Native overlay flags, icon detection and DPI coordinate conversion remain unchanged.

### Evolution paths

At level 10, open **Choose an evolution path**. Review a card, then choose **Choose this path permanently**, or **Decide later**. The three identities are **Web Architect**, **Hunter**, and **Night Weaver**. Before level 10 the panel offers a read-only preview. After selection it displays the saved identity and the dialog can be reviewed without changing it.

Implemented: unlock gating, path descriptions, deliberate permanent selection, persistence and panel feedback. Planned only: web pattern/strength abilities, hunting/tracking, moonlit silk and nighttime routines. Specializations currently grant no bonuses or behavioral abilities.

The existing `progress.json` gains a `specialization` key only when a path is selected. Loading a legacy save does not rewrite it. Level, XP, and unrecognized metadata are retained when saving; an unfamiliar saved specialization is preserved and shown as unavailable instead of silently replaced. Failed selection writes leave the choice uncommitted so the player can retry. Temporary files and atomic replacement remain in use. Existing pet, home and settings saves need no migration.

### Phase 2 validation

Run the unittest command above. The new suite covers exact stage boundaries, different stage geometry and movement, all three selections, level-10 gating, permanent choices, restart persistence, lazy legacy migration, unknown-field preservation, failed-write rollback, XP-based evolution progress, action priorities, sleep/wake transitions, frame-rate-independent blending, smooth stage morphs, all 21 stage/animation render combinations, UI selection, game-to-animation hooks and retained click-through flags. Tests use isolated temporary saves and mocked icons; they never edit real pet saves or desktop files.

Repeat these checks on Windows 10/11 before accepting Phase 2:

1. Repeat the nine accepted Phase 1 live checks, especially 125% icon alignment, transparent click-through, silk, tray, persistence and emergency exit.
2. Observe Baby → Juvenile at level 5 and Juvenile → Adult at level 10. Verify proportions and colors blend, walking remains smooth and no geometry jumps obscure an icon.
3. Watch idle breathing, walking, near-cursor fright, automatic/requested sleep, curled legs and waking. Feed while awake and asleep; approach during eating/celebration and confirm avoidance takes priority.
4. Gain a level near bedtime or during fright. Verify the celebration is deferred, then plays after waking or settling. Check level-up feedback with the panel closed and reopened.
5. Preview locked paths below level 10; at level 10 choose each path using separate disposable test profiles. Cancel once, select once, restart, and verify the saved choice cannot be overwritten. Check each planned ability label.
6. At 125% and 150%, inspect panel/dialog fit and keyboard focus. On short screens the management panel scrolls rather than clipping controls. Confirm settings and Quit still work while an evolution dialog is open.
7. Compare CPU use with Phase 1 while walking, idle, sleeping and hidden. Confirm the breathing remains unobtrusive and no animation causes clicks to be captured.

Automated/offscreen checks do not establish native interaction behavior, perceived animation quality or actual CPU use. The primary-monitor-only and synchronous Explorer-scan limitations from Phase 1 remain. No multiple pets, breeding, new species or specialization abilities are included.


### Phase 2 review hardening

The review adds regression coverage for atomic replacement failures, invalid UTF-8/JSON/non-finite saves, unknown metadata retention, Explorer restarts and malformed records, temporarily absent displays, exact cursor contact, delayed celebration interruption, repeated dialog disposal, bounded controller state, timer/animation ownership, and shutdown with a nested modal dialog. The Explorer API contract and 125% coordinate conversion are tested with mocks; native click-through flags are asserted. All save tests and lifecycle subprocesses use temporary LocalAppData directories.

Unreadable or malformed existing saves are now **retained byte-for-byte**. The app can run with fallback values, but saving that file is refused and logged until the original is recovered or repaired outside gameplay. This prevents startup/shutdown from replacing recoverable data with defaults. Valid JSON saves keep unknown keys. Each write uses a unique temporary file, flushes to disk before atomic replacement, and removes staging files after failures. Simultaneous application instances remain unsupported.

Failed icon scans retain the last known anchors and silk; a successful empty scan still removes missing anchors. A temporary lack of a primary screen is tolerated during refresh. Closed evolution dialogs are scheduled for deletion, and shutdown explicitly stops stat animations and panel timers, rejects open dialogs, and closes the tray menu.

For a repeatable CPU microbenchmark with no icon or save access:

```powershell
.\.venv\Scripts\python.exe tests/benchmark_animation.py
```

On the review machine, a 50,000-tick controller run with allocation tracing averaged about 51 microseconds per tick and retained 24 additional bytes after warm-up. A 1536×864 offscreen frame with 25 silk edges, a nest and an Adult averaged about 1.6 ms CPU time across 300 frames. These are local measurements, not performance guarantees or compositor/Explorer measurements. The controller owns no timers and resting/hidden simulation retains the lower timer frequency. Native Windows composition, secure/fullscreen surfaces, real tray input, DPI changes, global shortcuts and real idle CPU still need the focused live checks above. Synchronous Explorer enumeration can still stall the UI if Explorer becomes unresponsive.


## Desktop and Overlay rendering modes

**Desktop Mode is now the default**, including when a legacy settings file has no rendering-mode field. It keeps Webby above the desktop icon host but below ordinary application windows. **Overlay Mode** retains the previous always-on-top, click-through behavior. Choose either in the panel's Desktop Atmosphere section; the choice is stored only in `settings.json` as `rendering_mode`. Pet needs, progression, specialization and home formats are unchanged. No migration tool or edits to real user saves are used during tests/development.

### Explorer architecture and approach

Explorer commonly hosts `SHELLDLL_DefView` (and its icon list) under a top-level `Progman` or `WorkerW`. Wallpaper-only WorkerW windows are not suitable foreground pet anchors. DesktopLayer enumerates top-level windows and looks for a visible Progman/WorkerW containing the visible icon view. This shell hierarchy is an implementation detail, not a guaranteed Windows API contract.

Webby remains an independent, transparent Qt tool window. In Desktop Mode the topmost flag is removed **and** native `SetWindowPos` puts only Webby's HWND immediately above the icon-host HWND in Z-order, below the ordinary windows that precede that host. Placement uses the host's immediate predecessor; an already-correct placement is left alone. Topmost predecessors are treated specially so Webby cannot accidentally become topmost. Calls include `SWP_NOACTIVATE`, `SWP_NOMOVE`, `SWP_NOSIZE` and `SWP_NOOWNERZORDER`. No application windows or Explorer windows are repositioned or restyled.

The implementation deliberately avoids `SetParent`, foreign ownership changes and Explorer's undocumented wallpaper-creation messages. Microsoft documents cross-process DPI-awareness reset risks for [SetParent](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setparent). The chosen supported mechanisms are [SetWindowPos](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowpos) and [GetWindow](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getwindow). The pet keeps its original top-level coordinate system, primary-monitor geometry and tested physical-icon-to-logical-coordinate conversion. Both modes retain input transparency; display/simulation code and procedural graphics continue unchanged.

A one-second, QObject-owned timer re-discovers the host and checks placement. It does not repeatedly demote an already-correct window. Explorer handles are never cached across checks. If discovery, placement or validation fails, **the pet layer is hidden and retried**, simulation continues, and the panel shows a waiting message. It never silently falls back to always-on-top. Overlay remains explicitly selectable. Hiding Webby skips native discovery. Shutdown stops the retry timer and hides the pet without changing foreign windows. Offscreen/non-Windows Qt backends disable native calls and report Desktop unavailable; Overlay remains usable for previews.

### Automated validation and remaining composition limits

Run the full suite with the unittest command above. Added coverage includes default/legacy/invalid configuration, persisted choice, native pointer-width bindings, both shell hosts, no-host/hidden-host/enumeration failure, foreign-window non-mutation, topmost demotion and predecessor handling, Explorer replacement, repeated native-handle stability, switching geometry/input flags, failed placement before/after showing, explicit Overlay fallback, pet visibility, status text and retry cleanup. Mocked Windows APIs are used; no real shell handles or desktop files are modified.

This is maintained desktop Z-order placement, **not an Explorer child/wallpaper embedding**. Shell Z-order can change between checks, so desktop activation or third-party window managers may cause brief displacement before the next check. Windows Show Desktop/Win+D, virtual desktops, shell replacements, live wallpapers and exclusive fullscreen surfaces have composition policies that mocks cannot establish. If the visible icon-host hierarchy is absent (including configurations that remove/hide that host), Desktop Mode waits rather than guessing. No guarantees are made for secure desktops or other virtual desktops. Real Windows composition still needs these focused acceptance checks:

1. Start with an existing configuration lacking `rendering_mode`: default Desktop. Open/move VS Code and Notepad across Webby and silk. They must cover the overlapping portions while uncovered desktop areas remain visible. Clicking desktop space or an icon must not bring Webby above the applications.
2. At **125% scaling**, verify icon targets, silk endpoints, nest position, cursor avoidance and animations. Confirm icons remain visible and single/double clicks and drag selection pass through pet/silk. Also spot-check 100% and 150%.
3. Switch Desktop → Overlay → Desktop repeatedly while apps overlap the pet. Overlay must stay above apps; Desktop must return below them with no coordinate jump, pet reset, focus theft or loss of click-through. Restart and verify the selected mode.
4. Hide/show Webby and silk in both modes. Exercise Feed, Rest, sleep/wake and level-up; confirm panel/tray access and Ctrl+Alt+Q remain available when Desktop is waiting.
5. Restart Explorer with the **normal Windows UI**, leaving DeskBug running. Expect temporary hiding/waiting and recovery after the desktop host returns (normally within the one-second check). Confirm normal application windows and desktop icons are unaffected. Do not kill Explorer as part of automated tests.
6. Exercise Win+D twice, taskbar Show Desktop, virtual-desktop switching, monitor hotplug and scale/work-area changes. Record any shell-specific hiding or displacement. Confirm graceful waiting/recovery and unchanged primary-monitor alignment.
7. Quit while waiting, in either mode, and with the evolution dialog open. Confirm the tray disappears and the process exits. Compare idle CPU with the previous build; the new check only enumerates top-level windows once per second in visible Desktop Mode.
