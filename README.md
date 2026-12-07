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
- `pet.py`: generic pet identity and serializable state.
- `pet_manager.py`: collection ownership, legacy import, CRUD/selection and the needs adapter.
- `pet_storage.py`: schema validation, atomic collection persistence, backup recovery.
- `species.py`: extensible metadata definitions; only the spider has a renderer.
- `eggs.py`: immutable egg records, UTC timing, and relationship validation.
- `incubation.py`: starter claim, observation, and hatch domain operations.
- `egg_panel.py`: nursery tab, egg cards and visible-only refresh lifecycle.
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
- `pets_panel.py`: owned pet cards and active companion selection.
- `localization.py`: stable English/Turkish UI catalog and runtime text bindings.
- `metamorphosis.py`, `metamorphosis_panel.py`: same-identity cocoon lifecycle, UTC development and explicit transition UI.
- `save_operations.py`, `save_tools.py`: verified backups, New Game transactions and offline restore.

No new runtime dependency was added. Prefer small changes and keep simulation calculations independent of Qt where practical. Do not run development tests against real pet saves.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q main.py pet_panel.py desktop_icons.py graphics.py behavior.py webs.py state.py progression.py persistence.py evolution.py animation.py desktop_layer.py pet.py pet_manager.py pet_storage.py species.py eggs.py incubation.py egg_panel.py pets_panel.py localization.py save_operations.py save_tools.py metamorphosis.py metamorphosis_panel.py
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


## Phase 3.1: multi-pet data foundation

Branch: `feature/pet-ecosystem`, based on verified Phase 2.5 commit `3ffacea` on `feature/evolution-system`. This phase does not change the panel layout, animation artwork, native desktop integration or number of visible creatures. No runtime dependencies were added.

### Models and API

`Pet` has an immutable canonical UUID, species key, name, hunger, energy, happiness, level, XP, evolution-state dictionary and habitat dictionary. Life stage is derived from species and level so it cannot drift from progression. Hunger uses **0 = full, 100 = hungry**. The `PetNeeds` adapter exposes the existing inverse `food` scale to the current game and panel. The existing Progression class can bind directly to a managed Pet; its XP curve, stage boundaries and specialization gating stay unchanged. Standalone legacy Progression/PetState APIs remain available for compatibility and tests, but the running game uses the managed collection.

`PetManager` exposes `pets`, `get(id)`, `create(species, name)`, `update(id, **changes)`, `select(id)`, `selected_pet`, `default_pet`, and `save()`. Create/update/select validate and persist their changes, rolling back their in-memory operation on write failure. Unknown IDs raise KeyError; invalid fields/species raise ValueError; failed persistence raises OSError. `save()` itself returns a boolean, matching existing gameplay save handling. The game adapters edit needs/progression in memory before saving, as before; those runtime changes can remain unsaved if disk writes fail. Logs report failures.

Species definitions are metadata, separate from characters and behavior. Spider uses the existing Baby/ Juvenile/Adult thresholds. Caterpillar has young/growing/mature placeholder **data labels only**, with `desktop_ready=False`; no caterpillar sprites, hatching, metamorphosis or simulation are enabled. `register_species(SpeciesDefinition(...))` allows future metadata additions without changing collection format. Unknown stored species/fields are retained when loading; unknown species report an Unknown life stage until a definition is available.

**Selection is data-only for this phase.** The desktop renderer, needs timer, animations and pet panel remain bound to `default_pet` (Webby), even if a developer selects another stored record. Additional records are not displayed or simulated, and no creation/selection controls are exposed to players. Later work must explicitly add renderer/behavior support before activating another species.

### Versioned collection and migration

The running game now treats `%LOCALAPPDATA%\DeskBug\pets.json` as authoritative for pet needs, progression/evolution and home. Its initial schema is:

| Field | Meaning |
| --- | --- |
| `schema_version` | Integer `1`; future higher versions are not downgraded |
| `default_pet_id` | Stable Webby UUID |
| `selected_pet_id` | Persisted valid pet ID (data-only selection) |
| `pets` | Validated records keyed by unique IDs within the collection |
| `migration` | Original decoded legacy snapshots and import source |

On first startup without a valid collection, migration **reads** `pet_data.json`, `progress.json`, and `home.json`. It imports existing nourishment/energy/happiness, level/XP, specialization (including unfamiliar values), and the home name/metadata. Food becomes `100 - food` hunger. Missing/invalid legacy values use the same safe defaults as Phase 2.5; unreadable sources are logged. The original legacy files are **never written, renamed, moved or deleted by migration or subsequent running-game saves**. Settings remain in `settings.json` and continue functioning normally; they are not part of collection migration.

Webby uses a deterministic UUID derived from `deskbug:legacy:webby` and the unique origin marker `legacy:webby`. Collection validation requires exactly one matching default spider and rejects duplicate IDs/origins. Once a valid collection exists it is loaded directly, never merged with or overwritten from stale legacy values. Repeated startup therefore does not duplicate Webby or reset progression. Legacy snapshots and unknown JSON metadata are retained in the collection; the original bytes stay in their original files.

Writes validate the whole collection, flush a unique temporary file, and replace atomically. `pets.json.bak` retains the previous **distinct** valid collection; identical saves skip replacement and preserve that backup. Both collection files should be backed up along with the rest of the DeskBug data folder. There are no collection timers, worker threads or per-frame writes.

### Corruption and compatibility policy

1. Use the primary collection when it validates fully.
2. If it is missing/corrupt, load the validated backup and restore the primary. Recovery may lose changes made after that backup.
3. If neither is usable, rebuild one Webby from the untouched legacy sources (or safe defaults for a new profile). Pets/progress that existed only in the damaged collection cannot be reconstructed from legacy data.
4. Before replacing a corrupt primary or backup, preserve its exact bytes in an exclusive `pets.json[.bak].corrupt-<UUID>` file. These diagnostic copies are never overwritten. Failed writes retain the existing primary; staging files are cleaned up.
5. A higher schema version in either source is preserved. Collection saving is disabled rather than downgrading it. The current game can display a legacy-backed fallback Webby in memory, but new pet/progression changes will not persist until run with a compatible version or the collection is deliberately recovered outside the app. No new error UI was added in this phase; consult the log and `manager.store.read_only`/`manager.load_status` for diagnostics.

The format currently has one schema version; future versions need explicit migration functions before being accepted. Multiple simultaneous DeskBug processes are still unsupported. Automatic migration is one-way: older releases will continue reading their stale legacy saves; they do not see later collection progress. Keep the collection when upgrading, and do not alternate old/new releases expecting synchronized progress.

### Validation and next steps

Run the standard full unittest command above. New tests cover ID stability, uniqueness, stage derivation, creation/retrieval/update/selection, restart persistence, repeated migration, byte-for-byte preservation of all three legacy saves, evolution and needs adapters, duplicate records, invalid stats/selection, backup and legacy recovery, corrupt-copy preservation, future schema protection, failed/unchanged writes, species registration and a panel/animation/layering/restart integration case. Test profiles live entirely in temporary directories; no real user saves are opened or edited. The original 41 tests are retained.

The Phase 2.5 native layering implementation and icon/DPI conversion are untouched. Offscreen tests cover both rendering modes, transparency flags, 125% conversion, animations, tray/shutdown lifecycle and panel behavior. Native composition and actual click-through cannot be established offscreen. A focused Windows smoke check should verify the migrated Webby has the same stats/home/path, Feed and Rest survive restart, Desktop/Overlay still work at 125%, and there is still exactly one visible pet. Use a disposable profile if testing migration manually, never delete real saves to force an import.

Future work can add species-specific behavior and a deliberate pet-selection UI, then a renderer allocation policy. None of that is enabled here: no egg hatching, breeding, new sprites or simultaneous creatures are implemented.


## Windows COM and DPI startup ordering

The GUI entry point calls `windows_startup.configure_gui_com()` before importing application/Qt dependency modules. It sets `sys.coinit_flags = 2` on Windows, selecting STA for pythoncom/comtypes initialization. `desktop_icons.py` applies the same policy for direct imports but loads pywinauto **lazily**, only after QApplication exists and only on its GUI thread. The standalone desktop-icons diagnostic now creates QApplication first too.

Root cause in the installed pywinauto 0.6.9: its import chooses MTA unless a COM policy is supplied, imports comtypes (which initializes that apartment), and imports win32functions (which attempts process-wide Per-Monitor V1 DPI awareness). Previously `main.py` imported desktop_icons/pywinauto before constructing QApplication. Qt then attempted OLE/STA on an MTA thread (`RPC_E_CHANGED_MODE`, 0x80010106) and attempted its process DPI initialization after awareness was already fixed (`Access is denied`). Importing Qt classes alone does not initialize QApplication's Windows platform plugin.

Qt now initializes OLE and DPI before the automation package loads. Qt 6's normal [Per-Monitor V2 high-DPI behavior](https://doc.qt.io/qt-6/highdpi.html) is retained; there are no DPI overrides, custom process-awareness setters, warning filters, patched dependency files or extra COM initialization/uninitialization calls in production code. Pywinauto's later legacy DPI-setting attempt cannot replace Qt's established process setting; [Windows does not permit resetting an already-established process DPI context](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setprocessdpiawarenesscontext). The [STA configuration follows pywinauto's documented COM policy](https://pywinauto.readthedocs.io/en/latest/HowTo.html#com-threading-model). Pywinauto may emit its informational Python UserWarning that externally defined coinit_flags=2 are being applied; it is not suppressed.

Regression tests assert that importing main/desktop_icons loads no pywinauto/pythoncom/comtypes, automation is rejected before QApplication or from worker threads, the lazy factory forwards the same win32 backend, and the STA policy is idempotent. On Windows, a fresh offscreen subprocess also imports the real installed pywinauto and verifies a balanced OleInitialize/OleUninitialize call succeeds. It creates no visible widgets and performs no desktop enumeration. Existing 125% coordinate and layering tests remain unchanged.

Live Windows checks still required: launch `python main.py` normally at 125%, confirm both original Qt warnings are absent, then check icon-center alignment, silk/nest placement, click-through, Desktop/Overlay switching, and scaling/monitor changes. Offscreen Qt does not exercise the native Windows platform plugin's DPI negotiation. The physical-coordinate / Qt devicePixelRatio conversion is unchanged, but live alignment must be rechecked because Qt can now successfully own the intended Per-Monitor V2 context. If a host/IDE or third-party package initializes MTA or DPI awareness **before** DeskBug starts, changing sys.coinit_flags cannot undo it: use a fresh interpreter and inspect that earlier initialization rather than suppressing the diagnostic. Running the desktop-icons diagnostic requires an interactive Windows session and should use the same virtual environment.


## Phase 3.2: egg incubation and explicit hatching

Continue on `feature/pet-ecosystem`. Open the tray panel and choose **Eggs**. The nursery starts empty on both new and existing installations. Click **Claim Starter Egg** to receive exactly one Common/moss caterpillar egg for this saved collection. Nothing is silently granted. The default incubation is **120 seconds**. The progress bar and remaining time update every five seconds only while this tab is visible; opening it recalculates offline progress immediately. There is no background incubation thread or high-frequency timer.

When ready, the card offers **Hatch**. Until clicked, the egg remains ready indefinitely. Hatching creates **Moss**, a caterpillar stored in PetManager, and marks the card Hatched. Webby remains the only desktop creature and the selected pet is not changed. Caterpillar behavior/sprites, multi-pet rendering, breeding and Phase 3.3 are not implemented. The Webby tab retains movement, care, evolution, webs/nest, settings and Desktop/Overlay behavior. The separate nursery tab keeps the management panel compact and scrollable on short screens.

### Configuring incubation

`settings.json` supports `starter_incubation_seconds` (integer 1–604800, default 120). Change this value in the LocalAppData DeskBug settings file **while DeskBug is closed**, preserving the other keys. It affects only eggs claimed afterward; each egg retains its own saved duration. There is no incubation-duration control in the player UI yet. Tests/developer integrations can supply `PetManager(directory, clock=..., incubation_seconds=...)` without changing any real settings. Gameplay uses the normal aware UTC clock.

### Egg records and transaction safety

Eggs use a versioned `incubation` namespace **inside the existing `pets.json` collection**:

| Field | Meaning |
| --- | --- |
| `schema_version` | Egg schema version 1 (independent of collection schema 1) |
| `starter_claimed` | Persistent one-time claim flag |
| `eggs` | Validated egg records |

Each egg stores its unique UUID, registered `species_id`, aware UTC `created_at`, incubation duration in seconds, status (`incubating`, `ready`, `hatched`), optional rarity/visual variant, optional linked pet UUID, and an observed elapsed-time floor. Unknown record metadata is retained. Existing Phase 3.1 collections without the namespace are valid and represent an empty nursery. Merely loading them does not create an egg or a claim flag. The three original legacy files remain read-only migration sources, and no destructive migration or separate egg file is required.

A starter has a deterministic egg UUID and persistent claim marker, so repeated clicks/restarts return the same egg. A hatch pet UUID is deterministically derived from its egg UUID. The manager commits the new pet **and** the egg's hatched/link state in one atomic collection replacement. It never calls a separately-persisting pet creation operation followed by a second egg save. Repeated Hatch calls return the linked pet. Normal failed saves roll back both in-memory changes. Interruption before replacement leaves the old state; interruption after replacement leaves the whole committed pair. Even an uncertain successful-write result reuses the same pet identity on retry. This guarantee assumes one DeskBug process, as with previous phases; concurrent writers remain unsupported.

The existing unique staging files, disk flush, validated previous-state backup, corrupt-byte archives, future collection schema protection and no-op save detection all apply to eggs. Known egg-schema validation also runs on collection/backup reads and writes, including species, IDs, timestamps, claim uniqueness and pet links. Higher future egg schemas are preserved opaquely; nursery actions are disabled rather than resetting that namespace. Other pet data can still be saved without changing it.

### Clock and recovery policy

Elapsed time is a pure calculation from aware UTC timestamps. Timezone-offset timestamps normalize to UTC. Invalid/naive timestamps and invalid durations are rejected, never converted into an instantly ready egg. Negative elapsed time clamps to zero; saved observed progress is a floor, so a backward clock change cannot undo already observed incubation. Ready and hatched states never regress. A forward clock jump can complete incubation: the app uses the local wall clock and cannot distinguish an intentional clock adjustment from a legitimate offline interval without an external trusted clock. No network time service is used. Offline elapsed time during a backward clock jump cannot be recovered until wall time catches up, beyond the saved progress floor.

Malformed primary saves, including invalid egg timestamps or relationships, recover from the last validated backup while preserving the broken file's exact bytes. Because eggs and pets share a transaction, recovery restores their relationship together. The backup is the previous distinct committed snapshot, so recent updates can roll back. If both snapshots are unusable, the existing legacy fallback can recover Webby but cannot reconstruct later collection-only eggs/pets/claims; corrupted evidence is retained. One-time-claim persistence cannot survive complete loss/replacement of the saved state. No healthy collection is reset to add the starter egg.

### Tests and Windows verification

Run the full unittest command above. Egg tests use injected clocks and temporary directories (no sleeping or live desktop enumeration). They cover timing boundaries, offline time, UTC offsets, backward clock changes and progress floors, invalid timestamps/durations/species, explicit hatch gating, claim uniqueness, duplicate records, repeated/restarted hatch calls, failed claim/hatch rollback, interrupted/uncertain saves before/after replacement, backup recovery, legacy file preservation, future nested schemas, configuration, UI states and refresh-timer cleanup. The existing Windows COM/DPI, desktop-layering, animation, progression, migration and shutdown suites remain in the regression run.

Live Windows checks remain focused: confirm the new tab and cards fit at 125% (and on a short screen), claim once, close/reopen after two minutes, explicitly hatch once, restart and confirm the Hatched card plus exactly one visible Webby. Check Hatch/claim retry feedback if the data folder is temporarily unwritable using a disposable profile, and confirm Desktop/Overlay, icon alignment and click-through remain unchanged. Automated offscreen tests do not establish native Windows composition or actual monitor scaling. No real saves are opened or modified during development tests.


## Phase 3.3: caterpillar companion and active selection

Branch: `feature/caterpillar`, based on verified Phase 3.2 commit `6966b5d`. This section supersedes the earlier phases' data-only selection and caterpillar-not-rendered policies. No dependencies, persistence schema upgrades or destructive migrations were added.

### Play and switching

Open **Pets** in the tray panel. Every owned pet card shows name, species, level, life stage and nourishment/energy/happiness. **Bring to desktop** activates a supported companion; the active card says **On your desktop**. Hatch the existing starter egg in Eggs to unlock Moss, then choose it in Pets. Hatching still does not switch pets automatically.

The existing selected_pet_id now controls the visible pet after restart. Switching never creates a pet: the manager saves the new selection and both pets' latest state, then the existing QWidget is rebound to the chosen model, needs adapter, progression and character controller. Selection-write failure leaves the previous selection, references and timer intact. The prior animation controller is detached (it owns no timers); stat animations are stopped and the panel, care controls, tab title and tray text update immediately. The same HWND, click-through flags, Desktop/Overlay settings and movement/layer timers remain in use. Unsupported stored species fall back to Webby for rendering without deleting the saved record/selection; their cards are unavailable. User-facing switches go through the overlay's `switch_pet(id)`, not raw data-only `PetManager.select`.

Only the active pet's needs decay, sleep recovers energy and behaviors run. Inactive pets freeze safely; no offline needs decay or unattended simulation is introduced. The active needs-minute timer restarts when switching. Runtime position, target/rest/sleep flags and silk anchors are cached by pet ID for the session. A newly activated pet starts at the current desktop position and chooses its own target. Temporary eating, fright and celebration poses are not resumed when returning to a pet; a saved in-session sleep flag restores sleeping. Position/session caches are not written every frame or restored across application restarts, matching the existing startup-position policy.

### Caterpillar character and mechanics

Moss uses the same time-based CharacterAnimation blend controller and QPainter rendering architecture. Soft green overlapping segments form a rounded body with tiny legs, antennae, a two-eye face and restrained highlights. Walking uses alternating segment waves; idle/resting breathes gently, fright contracts the body, sleeping curls it, waking stretches, and eating brings a leaf to the face. Level celebrations remain subtle. Growth changes size slightly and uses Young/Growing/Mature stage labels; **no caterpillar metamorphosis** is implemented.

Species capabilities control renderer, silk/nest use, specialization access, cursor reaction radius, escape pace, pause probability and XP sources. Moss crawls more slowly than Webby, pauses more often, and sleeps in place at low energy or when Rest is requested. It receives **2 XP per 200 logical pixels of ordinary exploration**, with fractional distance carried in habitat metadata, **2 XP for feeding that actually improves nourishment**, and **1 XP for affection that actually improves happiness**. Full/fully happy pets cannot repeatedly earn care XP without receiving a benefit. Cursor escape travel does not award exploration XP. The existing per-level XP curve is reused. Caterpillars do not build silk or receive spider specializations; the specialization selector is hidden for them. Both pets keep independent stats, XP, level, evolution dictionaries and egg relationships.

Webby's silk construction, stage profiles, nest/home, specialization choice and cursor avoidance remain enabled. Webs and nests are **not painted while a caterpillar is active**; their data is not reassigned to Moss. Silk visibility controls are disabled for Moss and restored when Webby returns. Existing session webs are cached and rebound by icon names on return, so moved icons update endpoints and missing anchors are dropped. A missing Explorer scan retains known anchors as before. Webs remain session-only, as in previous phases: they do not survive quitting; the saved home/nest name does. No permanent Webby home/evolution data is reset on a switch.

### Files changed

| Files | Change |
| --- | --- |
| `main.py` | Single-window binding, safe switching, session cache, capability dispatch and exploration XP |
| `pet_manager.py` | Selection rollback on exceptions as well as failed-write results |
| `species.py`, `animation.py`, `behavior.py` | Capabilities, species growth/movement profiles and shared time-based controller/pure gait helpers |
| `graphics.py`, `webs.py` | Caterpillar painter, renderer registry, silk capability gating and shared level-up feedback |
| `progression.py` | Species stage/growth and spider-only specialization gating |
| `pet_panel.py`, new `pets_panel.py` | Owned pet cards, live active-state binding and care XP |
| `egg_panel.py`, `desktop_layer.py` | Species-neutral status text; no native window API or icon coordinate changes |
| New `tests/test_caterpillar.py` | Logic, renderer, switching, failure, restart and shutdown regressions |
| `tests/test_pet_ecosystem.py` | Update two previous data-only-selection assertions to the new active-selection policy |
| `tests/benchmark_animation.py`, `README.md` | Reproducible caterpillar timing and documentation |

### Validation, performance and limits

Run the full unittest and compile commands above. Phase 3.3 covers species movement/pause differences, deterministic body waves, time-based blending, all seven caterpillar animation renders, independent care/XP, sleep/wake, selection persistence with a real hatched identity, manager failure/exception rollback, unchanged HWND/timer counts after repeated switches, old-controller release, web hiding/restoration after icon movement, Desktop/Overlay input flags, Pets cards, unknown-species fallback and a timed full-application subprocess that restores a selected hatch, switches and shuts down cleanly. The original regressions remain; only the two assertions specifically enforcing Phase 3.1's deliberately deferred caterpillar activation changed. Tests use temporary saves and mocked shell enumeration; no real saves or desktop files are modified.

No new recurring timer or background worker was added. Owned pet cards refresh through the panel's existing timer only when visible; inactive pets have no animation timers/controllers. There is one desktop painting pass. Normal motion keeps the existing 30 ms interval and resting/sleeping/hidden behavior uses 120 ms. The existing 5-second nursery and one-second desktop-layer checks are unchanged. The local offscreen benchmark measured the caterpillar controller at roughly **10 microseconds/tick** across 50,000 ticks (without allocation tracing) and caterpillar drawing on a cleared **1536×864** surface at roughly **0.47 ms/frame** across 300 frames. The Webby/25-web/nest frame on the same machine was about 1.41 ms; its controller figure includes tracing and is not directly comparable. These are CPU microbenchmarks, not Windows compositor/idle CPU guarantees.

Focused live Windows checks at 125% remain necessary:

1. Hatch Moss, use Pets to switch Webby → Moss → Webby repeatedly, and verify exactly one creature with no stale silk/sprite pixels or focus theft.
2. Check Moss's readable gait, cursor reaction, Feed/Pet/Rest and sleep/wake. Restart with Moss selected; confirm its name/stats/XP and hatched identity remain correct.
3. Preserve Webby's silk/home/path, switch to Moss, move desktop icons, then return to Webby. Verify only surviving anchors rebind and its specialization remains intact.
4. Exercise Desktop/Overlay and visibility in both species. Verify icon alignment and click-through, VS Code occlusion, tray access, monitor/scale changes and Ctrl+Alt+Q. COM/DPI initialization and native layering APIs have not changed in this phase.
5. Quit with either pet active, with Eggs/Pets visible and after multiple switches. Confirm a clean exit and normal idle CPU on target hardware.

Limitations remain: one primary-monitor creature, session-only silk, no inactive/offline needs simulation, no multiple simultaneous DeskBug writers, no breeding or metamorphosis, no new species and no pixel-art engine replacement. Phase 3.4 is not started.


## Phase 3.3.5: English/Turkish and safe New Game

Continue on `feature/caterpillar`. All existing gameplay remains available; Phase 3.4 is not started. A separate **Settings / Ayarlar** tab now holds rendering/visibility/animation preferences, language and New Game. Care, Eggs and Pets remain in their existing relative tab order.

### Localization

Choose **Language → English / Türkçe** in Settings. The preference (`language: "en"` or `"tr"`) is saved in settings.json and defaults to English for existing configurations. Labels, current messages, tabs, mode descriptions, tooltips, accessibility text, tray actions, egg cards, owned pets, growth labels, evolution paths and confirmation dialogs update without restarting. The confirmation text sizes itself after Qt applies its font/style so the backup/reset warning remains fully readable. Turkish catalog text is UTF-8 and the UI uses Segoe UI.

Translations live under stable semantic keys in `localization.py`. Translator owns weak widget/property bindings; language changes re-render the keys and notify dynamic views. There is no runtime search-and-replace of English text or distributed language branching. Model species IDs, UUIDs, egg relationships, save keys and progression values remain untouched. Pet names (including Webby, Moss and user-defined Unicode names) are inserted unchanged. Known species/stage/rarity labels are translated; unfamiliar user/custom metadata is preserved as supplied. Technical exception details remain in the local log; player-facing failures use localized, actionable messages. Restore CLI diagnostics remain developer-oriented English.

### New Game policy

**New Game / Yeni Oyun** requires a modal confirmation explaining the complete reset and the preserved preferences. Cancel is the default button; merely opening or cancelling it does not create a backup or change progress. After explicit confirmation:

- Exactly one Webby starts at level **1**, XP **0**, hunger **15** (nourishment 85), energy **75**, happiness **90**.
- No specialization, caterpillars, eggs, egg progress or previous claim state remains active. The player may explicitly claim one starter egg again, using the preserved incubation-duration preference.
- Active/inactive animation sessions, previous silk, targets and nests are detached/cleared. No old saved home name is imported. Webby may establish a new nest later through normal desktop refresh/gameplay.
- Language, Desktop/Overlay, visibility, animation pace and other settings remain unchanged.
- The original legacy pet_data.json, progress.json and home.json files are never written, renamed or deleted. Webby's stable default ID is retained; discarded pet/egg identities remain available in the pre-reset backup, not in the new active collection.

New Game is collection-wide. A single-pet reset is deliberately not exposed in this phase.

### Backup and transaction safety

Before changing active saves, the service creates `DeskBug/backups/<UTC timestamp>-<UUID>/`. It copies all existing known game saves/preferences (including collection/backup, baseline, legacy files and collection corruption archives) byte-for-byte. `live-state.json` additionally captures validated current in-memory collection state, including progress not yet flushed by normal gameplay. `manifest.json` records schema version, UTC creation time, reason, filename, byte length and SHA-256 for every file. The service reads all files back, checks hashes and validates the live collection **before** modifying any active save. Partial/unverified backup folders are not valid restore sources. Logs, temporary staging files and older backup directories are not game-save inputs and are not recursively copied.

A durable reset_transaction.json journal marks prepared/committed phases. The managed collection, its recovery backup and `game_baseline.json` are replaced atomically per file; the journal makes the multi-file operation recoverable. A normal failure or Ctrl+C rolls back using the verified pre-operation snapshot. If rollback cannot complete, collection autosaves are disabled and the journal remains for startup recovery. PetManager resolves any pending journal before loading/migrating saves. A crash before the durable committed marker restores the previous live state on startup; a crash after it retains the completed reset. A committed leftover journal can be cleaned up without undoing later gameplay.

Both active collection and collection backup are initialized to the fresh/restored state. The baseline is a fallback snapshot established by reset/restore: if both normal collection files later become corrupt, it prevents re-importing obsolete legacy progress. If that baseline is also unreadable, recovery uses a fresh state rather than silently reviving an old playthrough. Higher unsupported collection schemas remain protected from reset/downgrade. Fresh and restored state always pass the existing schema, egg relationship and stat validation; level 0 is never written.

Reset controls are disabled while the confirmation/operation is in progress and when collection writes are frozen. All gameplay replacement and rebinding happens synchronously on the GUI thread, using the existing single overlay. No worker thread, new recurring timer or dependency is introduced. Development and regression tests operate only in temporary profiles; the real user's saves are not reset or opened by tests.

### Restore a backup

1. **Quit DeskBug completely** (tray Quit or Ctrl+Alt+Q). Never restore while a DeskBug process is running.
2. Use the exact backup folder shown after New Game, or choose a folder under `%LOCALAPPDATA%\DeskBug\backups` containing a complete manifest and live-state.json. Keep the whole folder intact; do not edit snapshot files.
3. From the project folder, run:

```powershell
.\.venv\Scripts\python.exe save_tools.py restore "C:\Users\YOUR_NAME\AppData\Local\DeskBug\backups\TIMESTAMP-UUID" --confirm-restore
```

For a disposable/non-default profile, also pass `--data-dir "C:\path\to\DeskBug-data"`. The CLI refuses to restore without the explicit flag. It validates the source first, makes and validates a new backup of current progress, then uses the same transaction protocol to restore the chosen **whole gameplay collection**, including selected pet and egg links. Current preferences and legacy files remain unchanged. The original on-disk files and preferences remain available inside the snapshot for inspection; the automatic restore uses its live-state collection. Launch main.py again afterward.

Checksum/schema/journal failures stop the operation rather than guessing. Keep the original backup and data directory if storage is failing. Multiple simultaneous DeskBug writers, network/disconnected backup media and external modification of snapshot files are not supported. Backups and diagnostic copies are not automatically deleted; manage their disk usage deliberately. A verified backup protects application-level replacement errors, not against physical loss of the entire disk or deliberate changes to both data and its manifest.

### Validation and changed files

New tests cover complete bilingual key/placeholder coverage, Turkish Unicode, runtime switching across tabs/evolution/egg screens, preserved pet names and preferences, confirmation text layout/default Cancel, cancelled and reentrant reset, fresh stats, complete snapshot validation, restoration/CLI confirmation, selected pet/egg identity, partial writes, interrupted prepared/committed transactions, uncertain write results, Ctrl+C, rollback failures, baseline recovery and stale card/session cleanup. The complete Phase 1–3 regression suite is retained. Tests inject clocks, mock shell enumeration and use temporary save directories.

Created: `localization.py`, `save_operations.py`, `save_tools.py`, `tests/test_localization.py`, `tests/test_new_game.py`. Updated: `state.py`, `progression.py`, `pet_manager.py`, `main.py`, `pet_panel.py`, `pets_panel.py`, `egg_panel.py`, `desktop_layer.py`, and this README. Species identities, graphics, Windows native integration and save schemas did not need a rewrite.

Live Windows verification is still needed for font/layout fit at 125% and 150%, translated tray/menu interaction, confirmed/cancelled New Game on a **disposable profile**, and normal Desktop/Overlay/click-through after reset. Native composition, actual storage hardware failure and OS power loss are not fully established by offscreen/mocked tests. The automated suite does exercise recovery at the corresponding transaction boundaries. No single-pet reset, Phase 3.4, breeding, extra species or pixel-art overhaul was added.


## Phase 3.4: cocoon and butterfly forms

Continue on `feature/caterpillar`. This section supersedes the earlier phases' deferred metamorphosis policy. Only one desktop creature is still visible. No breeding, new registered insect species, new sprite engine, dependencies or Phase 3.5 features were added.

### Lifecycle and player actions

Select Moss in Pets. The care tab now includes a **Metamorphosis / Dönüşüm** card:

1. **Caterpillar:** normal crawling, care and exploration. Pupation unlocks at level **5** by default.
2. **Ready to pupate:** the Begin cocoon button becomes available. Nothing transforms automatically. A confirmation explains stationary/offline development and preservation of identity/progression; Cancel is the default.
3. **Cocoon:** the same pet becomes a stationary chrysalis. Care and needs decay pause, no exploration XP is earned, and no spider silk/nest is painted. The card shows progress and remaining UTC incubation time.
4. **Ready to emerge:** development is complete but the pet remains a cocoon indefinitely until the player chooses Emerge as a butterfly and explicitly confirms.
5. **Butterfly:** the same pet unfolds into its new form, gently hovers/flutters between targets, rests, avoids the cursor, eats and sleeps with folded wings. Existing care/exploration XP and needs resume. No new pet is created.

Both transitions are permanent lifecycle steps in the current playthrough; the existing verified backup/restore tool can restore an earlier collection if desired. Beginning or emerging twice, emerging early, transforming Webby or applying an action without explicit confirmation is rejected. If the selected pet changes or New Game replaces it while a confirmation is open, the dialog is cancelled and cannot apply to another pet.

### Identity and species architecture

The persistent species ID remains **caterpillar**, representing Moss's lineage and the original caterpillar egg. `evolution_state.metamorphosis` selects cocoon/butterfly **forms**, not new species records. Pet ID, player name, origin/ownership, egg-to-pet link, level, XP, hunger, energy, happiness, habitat and unrelated evolution/history metadata remain unchanged by the transitions. A butterfly is displayed as Butterfly/Kelebek in owned-pet details while its internal lineage and egg relationship remain stable. Webby retains its existing spider stage/evolution behavior.

`definition_for_pet()` derives renderer, movement profile and capabilities from the stored lifecycle. Stationary behavior is a capability rather than a species-name branch in the desktop loop. Butterfly flight follows existing logical desktop targets with a deterministic phase-driven lateral sway, smooth turning and a visual hover. Cocoon and butterfly use the shared time-based CharacterAnimation and QPainter renderer registry. The window/HWND, click-through flags, DPI conversion, layering modes and timer ownership are unchanged. Form changes detach old animation state; emergence briefly unfolds the wings before ordinary movement. Cached inactive sleep flags are discarded if the form changed while inactive.

### Configuration and time policy

While DeskBug is **closed**, preserve the other settings.json fields and optionally set:

```json
{
  "pupation_level": 5,
  "cocoon_seconds": 300
}
```

These are additions to the existing settings object, not a replacement file. Pupation level accepts 1–1000000; cocoon duration accepts 1–2592000 seconds. The default is a development-friendly **five minutes**. The required level is checked when beginning, and each cocoon saves its own duration; changing configuration later does not reset a cocoon already developing. Tests inject clocks and short durations rather than sleeping or changing real settings.

Development uses timezone-aware UTC timestamps. Offline time is calculated on reopening/reviewing the pet; there is no background worker or new lifecycle timer. The existing panel refresh observes development at most once per five seconds while the lifecycle card is visible (plus explicit bind/language/action refreshes). The saved elapsed floor prevents a backward clock change from undoing observed progress; ready/emerged states do not regress. Emergence timestamps are clamped no earlier than pupation if the clock moved backward. Forward clock jumps can complete development; the app uses local wall time and does not contact a trusted time server. Unobserved time during a rollback may not count until the clock catches up, as with eggs.

### Persistence and recovery

The optional `evolution_state.metamorphosis` record has its own schema version 1, state, UTC started_at, fixed duration_seconds, observed_seconds and eventual UTC emerged_at. Existing collections without the record remain valid and are not automatically transformed or rewritten into a cocoon. The collection schema stays version 1. Validation rejects invalid/naive timestamps, non-finite/out-of-range progress, missing/early emergence history and inconsistent completed states. A higher unknown lifecycle schema makes the collection read-only rather than overwriting/downgrading it.

Each transition updates one existing pet record through PetManager and the existing single atomic collection replacement. Normal save failures roll back the mutation, leaving the previous form retryable. A crash after atomic replacement restores the committed form on restart; a crash before it leaves the previous valid snapshot. The existing validated collection backup, exact-byte corrupt-copy preservation, New Game baseline/recovery journal and verified restore command also cover lifecycle records. Collection corruption can roll back the most recent transition to the previous valid backup, but cannot create a second pet. Legacy files remain untouched. Original egg validation continues checking the same lineage and UUID.

Cocoons progress while inactive or closed; they do not need an active desktop renderer. Their ordinary needs remain frozen during the cocoon. Other inactive pets retain the previous frozen-needs policy. Silk remains Webby's session data, hidden in the other forms and rebound on return. The full-game reset removes lifecycle progress along with eggs/other pets; restore recovers it with original identities.

### Changed files and verification

Created: `metamorphosis.py`, `metamorphosis_panel.py`, `tests/test_metamorphosis.py`.

Updated: `pet.py` (derived stages/record validation), `pet_manager.py` (lifecycle service), `pet_storage.py` (future-lifecycle protection), `species.py` (effective forms/profiles), `behavior.py` (pure flight step), `graphics.py` (cocoon/butterfly painters), `main.py` (stationary dispatch/form rebinding), `pet_panel.py` and `pets_panel.py` (lifecycle UI/form details), `progression.py` (lifecycle progress labels), `localization.py` (complete English/Turkish state/actions/dialogs), `state.py` (configuration), `tests/benchmark_animation.py`, and this README.

The full suite passes **161 tests**, including all prior 140 and 21 new tests. Coverage includes eligibility, explicit start/emergence/cancellation, offline time and rollback, identity/stats/ownership and historical metadata preservation, original egg links, repeat/early/invalid transitions, failed writes, interrupted commits, corrupt snapshot and verified restore recovery, unknown schemas, configuration, deterministic flight, all butterfly animation draws, bilingual confirmation/status UI, stationary needs/care freezing, inactive switching, native-mode flags and full-application cocoon/butterfly restore/shutdown. Test profiles and clocks are isolated; no real desktop files or user saves are modified.

No extra recurring timer was added. A cocoon uses the existing 120 ms idle animation interval; butterfly motion uses the existing 30 ms cadence and sleep/rest use the lower-frequency path. In the local 1536×864 offscreen rendering benchmark, 300 frames averaged approximately **0.26 ms CPU per cocoon frame** and **0.31 ms per butterfly frame**. These are local microbenchmarks, not Windows compositor/idle CPU guarantees. Use the existing benchmark command to reproduce on target hardware.

Live Windows verification remains necessary: at 125% (and a spot check at 150%), inspect both languages' lifecycle card/dialog fit; confirm cancel/start, close/reopen during cocoon development, explicitly emerge once, and restart with the same selected Moss and original stats. Switch to Webby and back in both Desktop/Overlay modes, verify exactly one visible creature and hidden/preserved spider silk, test cursor avoidance/sleep, icon click-through, monitor/scaling changes, tray exit and Ctrl+Alt+Q. Rendering/native window APIs and COM/DPI initialization were not changed, but offscreen tests cannot prove actual composition or perceived flutter quality. Validate storage failure behavior only with disposable profiles.

Launch remains:

```powershell
cd C:\Users\kerta\OneDrive\Desktop\DeskBug
.\.venv\Scripts\python.exe main.py
```


## Phase 3.5: polished pet collection

The existing **Pets / Dostlar** tab is now a collection with small procedural portraits and a single reusable detail page. Inspect any owned companion without changing the desktop actor; use **Bring to desktop / Masaüstüne getir** to activate it. The detail page shows level/XP, hunger, energy, happiness, active status, Webby's specialization or Moss's lifecycle status and remaining cocoon time. Caterpillar, cocoon and butterfly portraits use the same painter registry as gameplay. Player names remain untranslated and are rendered as plain text.

Expand **Filter and sort / Filtrele ve sırala** for lineage and life-stage/form filters, and acquisition, name, species or descending-level sorting. Caterpillar lineage includes its cocoon and butterfly forms; the form filter distinguishes them. The cocoon group includes ready cocoons; readiness can also be selected separately. Sorting is stable, so equal values retain acquisition order. Name sorting uses Unicode casefold rather than language-specific dictionary collation. Filters/sorts are temporary view preferences and never change the stored pet sequence, IDs or active selection. If an inspected pet disappears from the filtered result, inspection falls back to the visible active pet or first matching pet. No matches shows a translated empty state.

Collection updates use the existing visible-panel refresh, including after hatching, growth, specialization and metamorphosis. The list caches existing cards, portraits rebuild their static pose only when identity/level/form changes, and there is exactly one inspector. No collection animation timer, secondary window, dependency, storage schema or gameplay system was added. Pet activation still uses the existing single-actor switching path; Webby's silk/nest, egg links, saves, localization preferences and native desktop integration are unchanged. Switching failures are shown on both list and detail pages. Current collections are small; very large imported collections create a card per owned pet rather than virtualizing rows.

### Files and validation

Created: `collection_view.py` (pure, non-mutating filters/sorts and observed lifecycle queries), `pet_portrait.py` (static shared-painter portraits), `tests/test_collection.py`.

Updated: `pets_panel.py` (collection/inspector), `localization.py` (English/Turkish collection keys), and this README. Existing uncommitted Phase 3.4 changes remain intact. No model, save format, native API, desktop file integration or startup initialization changes were needed for Phase 3.5.

The regression suite passes **177 tests**: all 161 prior tests plus 16 collection tests. These cover identities/acquisition order and reload, stable non-mutating queries, lineage/stage filters, empty states, inspection versus activation, independent stats/XP, persisted selection, failed selection feedback, hatching/reset refresh, offline readiness/emergence and portrait changes, Unicode/runtime localization, portrait rendering, repeated refresh without new timers/cards/inspectors or disk writes, and single-window activation with Desktop/Overlay click-through flags. Tests and offscreen UI previews use disposable profiles; real user saves are untouched.

Run the full suite:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

Offscreen English/Turkish UI checks cannot establish actual Windows composition, font metrics at every display scale, perceived rendering or native input behavior. On Windows 10/11, spot-check the compact collection and expanded filters at 125% scaling (plus 150% if available), open each form's details, switch pets in Desktop and Overlay modes, and verify exactly one creature, hidden/preserved Webby silk, click-through and tray/emergency shutdown. Existing native integration regression tests pass, but no new live Windows acceptance result is claimed.

Launch from the repository:

```powershell
cd C:\Users\kerta\OneDrive\Desktop\DeskBug
.\.venv\Scripts\python.exe main.py
```

No changes are pushed to GitHub. Phase 4 is not implemented.
