# Test Plan — Crimson Desert Auto-Fishing v2.07.03

Target profile: **Crimson Desert build 2.07.03 / EXE 1.0.0.4090**, `bin64\CrimsonDesert.exe`
(size 326,183,832 bytes, SHA-256
`0B51531CCD56E3699C6AEE3101171CA3379A506ED5857308C35D35FB7859FE1E`).

Safety: unofficial mod — use at your own risk, **single-player/offline only**;
**back up your saves** before testing; never modify `CrimsonDesert.exe`; run **one
fishing ASI at a time**.

**Versioning:** the mod version tracks the supported game build version — currently
**2.07.03** (banner `CrimsonDesertAutoFishing v2.07.03`; game build 2.07.03 / EXE
1.0.0.4090). Future releases follow game updates; the pinned executable profile
(size, SHA-256, 17 prologues) lives in `src\common.h`, `src\targets.cpp` and
`tools\check_build_compat.py` and must be re-verified for each new game build.

**Status (2026-12-28):** automated checks PASS for the final v2.07.03 artifacts
(consumer `349D8BFC…0D2E` / diagnostics `A8689BBF…925F`); user in-game tests
**PASS** on the pre-bump diagnostics build `E991…` (v0.1.0, two catches), the
reset-liveness-fix diagnostics build `A868…` (v2.07.03, three catches — see §4)
and the **final consumer build `349D…`** (v2.07.03, catches work and zero files
created — see §5). Remaining optional manual coverage: extended C3/C4/C6/C8
scenarios and the resource-profile measurement.

## 1. Two build profiles (read first)

| | **A. Diagnostics / test build** | **B. Consumer release build** |
| --- | --- | --- |
| Purpose | Smoke testing + opt-in bug-report diagnostics | Customer release |
| Artifact | `dist\diagnostics\CrimsonDesertAutoFishing.asi` + `dist\diagnostics\CrimsonDesertAutoFishing.ini` | `dist\CrimsonDesertAutoFishing.asi` only (one file; **no INI**) |
| Build flag | `AF_DIAGNOSTICS` (logger + INI config compiled in) | Logging/config compiled out |
| Runtime disk writes | Creates/appends `bin64\CrimsonDesertAutoFishing.log`; auto-creates `CrimsonDesertAutoFishing.ini` when missing | **None** — no log file, no log handle, no INI, no disk writes |
| CRT / write-ish imports | Static `/MT` CRT + `WriteFile`/`FlushFileBuffers`/`CreateFileW` (logger/config) | Static `/MT` CRT; only pinned CRT-inherent write-ish imports allowed (`WriteFile`, `FlushFileBuffers`, `WriteConsoleW` — no mod code calls them); read-only guard imports `CreateFileW`, `ReadFile`, `GetFileSizeEx`, `CloseHandle` |
| Configuration | `Enabled`, `SkipStruggle`, `CatchDelayMs` (350), `WatchdogTimeoutMs` (15000), `LogCatch`, `VerboseLog` | None; internal constants 350 ms catch delay, 15000 ms watchdog |
| Activation | Automatic at launch via ASI loader; arms only after a manual hook | Same |
| Distribution | Test/diagnostics only — never ship to customers | Release asset |

Both profiles share the same hooks, fail-closed version guard, watchdog, and
manual cast/hook requirement. Install **only one ASI at a time** — never put both
profiles (or any other fishing ASI) in `bin64` together.

**Option 1 (accepted):** the consumer ASI keeps the static MSVC `/MT` CRT. UCRT
stdio initialization/teardown inherently imports `WriteFile`, `FlushFileBuffers`,
and `WriteConsoleW`; these three are the pinned, allowed write-ish imports, and
`tests\verify_artifact.py --profile consumer` **fails** on any other write/create/
delete API. The consumer build has no logger/config translation units, no
log/INI/config strings, and only reads `CrimsonDesert.exe` (`CreateFileW` +
`ReadFile`, `GENERIC_READ`/`OPEN_EXISTING`). Zero-file behavior is proven at
runtime by `tests\check_consumer_runtime.py` (separate host process) and validated
in-game by section 5's zero-file-activity check.

## 2. Automated checks (run from the repository root)

Prerequisites: Python 3.11+ with `pefile` (`pip install pefile`); the game EXE at
its default Steam path (or pass an explicit path to the compat check).

```powershell
# Game executable compatibility (same for both profiles)
python tools\check_build_compat.py

# Consumer ASI — default verifier target/profile (must be the logging-free build)
python tests\verify_artifact.py

# Diagnostics ASI + INI (profile must be explicit; consumer default would fail it)
python tests\verify_artifact.py --profile diagnostics

# Source audit (dual-profile assertions: consumer + diagnostics projections)
python tests\check_source.py

# Consumer runtime no-file proof (separate host process; does not touch bin64)
python tests\check_consumer_runtime.py

# Game executable compatibility
python tools\check_build_compat.py

# Packaging hygiene + record size/SHA-256 for section 7
Get-ChildItem dist -Recurse -File | Select-Object FullName,Length
Get-FileHash dist\CrimsonDesertAutoFishing.asi -Algorithm SHA256
```

`verify_artifact.py` defaults to the **consumer** profile and
`dist\CrimsonDesertAutoFishing.asi`; pass `--profile diagnostics` for the
diagnostics build. Every command must exit `0` and print `RESULT: PASS`; any
`[FAIL]` line is a release blocker.

| Command / profile | Required pass criteria |
| --- | --- |
| `tools\check_build_compat.py` | Game EXE size 326,183,832; SHA-256 `0B51531C…FE1E`; PE header profile (AMD64, ImageBase `0x140000000`, TimeDateStamp, SizeOfImage); all 17 verified 16-byte prologues at their RVAs. |
| `tests\verify_artifact.py` — **consumer** | Exists; PE32+ x64 DLL; only export `InitializeASI` (no MinHook/internal exports); imports allowlisted (`KERNEL32`, `bcrypt`, CRT companions) with no network/registry/injection/persistence/URL-download functions; **pinned CRT-inherent write-ish imports only**: `WriteFile`, `FlushFileBuffers`, `WriteConsoleW` (all three required; any other write/create/delete API fails); read-only version-guard imports present (`CreateFileW`, `ReadFile`, `GetFileSizeEx`, `CloseHandle`); **zero-config/zero-log strings absent**: no `CrimsonDesertAutoFishing.log`/`.ini`, `[AutoFishing]`, config keys/values, `LogInit`, `CONFIG:`, `VERSION_GUARD`, `REFUSED`, `WATCHDOG`, `HOOK: installed`, `ARM: `, `RESET: `, `CATCH: `, `INPUT_HOOK:`, `EVENT_SKIP:`; no `http://`/`https://`/URL/token strings; embedded EXE SHA-256 constant and all 17 hook-target prologues present; prints file size + SHA-256. |
| `tests\verify_artifact.py --profile diagnostics` | Same PE/export/import/string/prologue checks, plus diagnostics write imports (`WriteFile`/`FlushFileBuffers`/`CreateFileW`/`ReadFile`), diagnostics log/INI/config strings present, and sibling `CrimsonDesertAutoFishing.ini` with 6 default keys; prints file size + SHA-256. |
| `tests\check_source.py` (34 checks) | Consumer + diagnostics projections via `#ifdef AF_DIAGNOSTICS`: consumer excludes config/logger TUs and compiles logger API to no-op macros before formatting/locking; consumer `main.cpp` builds no log/INI paths; consumer TUs contain no log/INI/config literals or logging bookkeeping; fixed constants `350`/`15000`; consumer TUs write-free with read-only guard (`GENERIC_READ`/`OPEN_EXISTING`); `state::Configure` diagnostics-only; diagnostics retains 6 INI keys, 1011-byte embedded INI template, log wiring, clamps; mod version matches supported game build (`kModVersion` = diagnostics INI banner = embedded default = `2.07.03`); dual-profile build script excludes config/logger from consumer link and packages no consumer INI; `CHECK_SUCCESS` RVA `0x14C1C00` wired to `MH_CreateHook` (`0x14C1C50` never in code); all 17 RVAs/prologues; `InitializeASI`; hook ABI; event validation; input-hook target validation; arm-once/watchdog; fail-closed version guard order; forbidden APIs/headers/URLs absent. |
| `tests\check_consumer_runtime.py` | Spawns a separate 64-bit Python host in `build\consumer_runtime_check` (scratch; never `bin64`), copies the consumer ASI, loads it with `LoadLibraryW`, calls `InitializeASI` twice, waits ~1.5 s, and asserts zero files created/modified/removed next to the ASI (no `.log`/`.ini`). The non-game host fails the version guard closed, so this proves startup/guard/twice-init file silence, not the hook-installed path (covered by the static import/string audit + section 5 in-game zero-file check). |
| Packaging | `dist\` root contains only the consumer `CrimsonDesertAutoFishing.asi` among mod artifacts (no `.ini`, no `.log`, no diagnostics build); `dist\diagnostics\` contains the diagnostics ASI + INI; other `dist\` subfolders (e.g. `dist\nexus\` release-page assets) hold no mod binaries; `bin64` is left untouched by verification. |

## 3. Static review checks (architect cross-check)

Review `src\hooks.cpp`, `src\main.cpp`, `src\state.cpp`, `src\config.cpp`,
`src\version_guard.cpp`, `src\targets.cpp` and confirm:

- **Hook ABI signatures**: `CheckSuccess` returns `uint8_t` from an `int64_t` arg
  (never widen the return); `GetResult` returns `uint8_t`; state handlers are
  `void __fastcall(void*, void*)`; `REEL_TICK_1` takes 4 pointer args; `PULL_CHECK`
  takes 3 pointers + `float` (4th arg in XMM3); `SEND_EVENT`/`INIT_EVENT` match their
  verified call signatures. Every detour calls the trampoline with the original
  arguments and null-checks the trampoline; all hooks stay disabled unless the
  guard passed.
- **Event validation**: `INIT_EVENT` and `SEND_EVENT` are only called via verified
  RVAs (`0x1A17720`, `0x958CBE0`); event id/value are read from `0x6ED980C` /
  `0x6ED9810` and rejected when `0`/`0xFFFFFFFF` or `id > 0x225`; event target
  chain is validated with `SafeRead` + `IsReadableRange`; a single in-flight send
  claim (`TryBeginEventSend`/`EndEventSend` scope) plus a second `IsEventSent`
  re-check and `MarkEventSent` prevent duplicate events; the 256-byte buffer and
  `0xFFFF` descriptor are initialized before sending; diagnostics per-catch logging
  uses `TryClaimCatchLog` so at most one `CATCH:` line is emitted at INFO level
  (compiled out in the consumer build).
- **Input hook target validation**: dynamic vtable walk uses `SafeRead` +
  `IsPlausibleUserPtr`; target must pass `IsGameExecutableAddress` (inside
  `g_gameBase` + `SizeOfImage`, committed executable memory); a self-hook guard
  ignores `&hkIsInputActive`; `IsExternalJumpDetour` rejects `0xE9` jumps leaving
  the game image while allowing in-image jmp thunks; `MH_CreateHook`/`MH_EnableHook`
  failures remove the hook, retry rate-limited, and give up after
  `kMaxInputHookInstallFailures` (8) with `kInputHookGaveUp`; install runs in a
  `try`/`catch(...)` wrapper; action-ID globals are validated (reject
  `0`/`0xFFFF`/`0xFFFFFFFF`/below `kMinPlausibleActionId`) with hash fallbacks.
- **State arm-once / watchdog**: `state::Arm` returns true only on the
  disarmed → armed `g_armed` CAS transition, so repeated `CATCH_ING` ticks do not
  restart the catch timer or clear `eventSent`; `CATCH_ING` flag `2` resets stale
  state instead of arming; `CheckWatchdog` disarms via a `g_catchStartMs` CAS so a
  raced reset/re-arm cycle is not wiped.
- **Version guard fail-closed**: `VerifyGameProfile` runs before `MH_Initialize` /
  `MH_CreateHook`; checks image base, PE header fields, on-disk size and SHA-256,
  and all 17 prologues; on any mismatch it returns without installing hooks —
  diagnostics logs `REFUSED: executable profile mismatch (...)`; consumer silently
  falls back to vanilla (no files, no UI, no crash). `InstallFishingHooks` failure
  removes created hooks and uninitializes MinHook.
- **Diagnostics config & INI clamp (Profile A only)**: `CatchDelayMs` clamped to
  `0..5000` (default `350`); `WatchdogTimeoutMs` clamped to `1000..120000`
  (default `15000`); invalid values log a warning and fall back to defaults;
  missing INI is created with defaults; `Enabled=0` (or `SkipStruggle=0`) installs
  no hooks; unknown keys warn; malformed or oversized INI never crashes.
- **Diagnostics log behavior (Profile A only)**: append-only
  `CrimsonDesertAutoFishing.log` beside the ASI in `bin64`; flushed lines with local
  timestamp and level; per-frame messages use `LogWriteRateLimited`; debug lines
  only with `VerboseLog=1`; `LogCatch` gates the per-catch `CATCH:` lines;
  armed/reset/watchdog/refused transitions are each logged once per catch. Logs
  contain local install paths (module/config/log/EXE) — treat as sensitive and do
  not post publicly.
- **Consumer zero-config / zero-log (Profile B, Option 1)**: no INI, no log file,
  no log handle, no disk writes; logging/config is compiled out (not a runtime off
  switch): the consumer build excludes the config/logger translation units
  (`AF_DIAGNOSTICS` undefined), `logger.h` compiles its API to no-op macros before
  formatting/locking, `main.cpp` builds no log/INI paths, and consumer TUs contain
  no log/INI/config strings or keys (`CrimsonDesertAutoFishing.log`/`.ini`,
  `[AutoFishing]`, `Enabled=`, `CatchDelayMs`, `WatchdogTimeoutMs`, `LogCatch`,
  `VerboseLog`, `LogInit`, `CONFIG:`, `VERSION_GUARD`, `REFUSED`, `WATCHDOG`,
  `HOOK: installed`, `ARM: `, `RESET: `, `CATCH: `, `INPUT_HOOK:`, `EVENT_SKIP:`);
  catch delay `350` ms and watchdog `15000` ms remain compiled-in constants;
  watchdog and version guard are kept. Static `/MT` CRT inherently imports
  `WriteFile`, `FlushFileBuffers`, `WriteConsoleW` (UCRT stdio init/teardown) —
  the exact pinned allowlist; any other write/create/delete import is a blocker.
  Mod file access is only the read-only EXE profile read (`CreateFileW` +
  `ReadFile` + `GetFileSizeEx` + `CloseHandle`, `GENERIC_READ`/`OPEN_EXISTING`)
  and the loader reading the ASI; the init worker thread exits after setup (no
  persistent thread/timer/polling). Runtime no-file proof:
  `tests\check_consumer_runtime.py`; in-game proof: section 5 zero-file check.
- **Automatic activation & UX**: the loader starts the worker at game launch; no
  menu, hotkey, toggle, overlay, or indicator; the mod arms only after a manual
  hook (cast and hook stay manual — not hands-free fishing). Disable = close the
  game and rename/remove the ASI; uninstall = delete only the mod file.

## 4. Manual test matrix — Profile A: Diagnostics/test build

> Profile A (`dist\diagnostics\CrimsonDesertAutoFishing.asi` + `.ini`, built with
> `AF_DIAGNOSTICS`) is the logging/INI diagnostics build. It is **not** for customer
> distribution; see section 1 for the profile split.
> **Privacy:** the log records local install paths (module path, config/log paths,
> EXE path/hash). Share logs only privately with maintainers in a bug report; do
> **not** post full logs publicly.

### User in-game smoke test — PASS (2026-12-28)

- **Tested artifact:** installed pre-bump diagnostics/test build in `bin64`
  (`CrimsonDesertAutoFishing.asi`, 216,576 bytes, SHA-256
  `E9914E39C1AA3CAD034FCD4A9614C15F782007A8A3AA9714683AE02E466E63C7`, banner
  v0.1.0) + 726-byte INI (`B6FC848E…51EC`). This is the pre-profile-split test
  build, now historical (see §7).
- **Environment:** Crimson Desert 2.07.03 / EXE 1.0.0.4090 (log: size 326,183,832;
  SHA-256 `0B51531C…FE1E`; timestamp `0x6B2386B5`; SizeOfImage `0x13C1F000`).
- **User result: PASS.** Cast + bait → bite → right button hooks the fish; the
  struggle/reel minigame was completely skipped and the fish was immediately
  caught. Two consecutive catches verified in one session:
  - Catch 1 (22:04:37.975 local): `ARM: CATCH_ING p2_flag=0` → 22:04:38.341
    `CATCH: GET_RESULT forced 1 (orig=0) elapsed=359ms` → 22:04:38.343
    `[WARN] EVENT_SKIP: invalid catch event data (evtId=0x1D438D1D
    evtValBits=0x104); skipped` → 22:04:38.345
    `RESET: CATCH_ING_STATE2 armedFor=359ms eventSent=0`.
  - Catch 2 (22:05:28.688 local): same sequence; `GET_RESULT forced 1 (orig=0)
    elapsed=359ms`, `EVENT_SKIP`, `RESET: CATCH_ING_STATE2 armedFor=359ms
    eventSent=0` at 22:05:29.041.
- **Startup/guard/hook evidence (21:54:32–21:54:34 local):** banner
  `CrimsonDesertAutoFishing v0.1.0`; `VERSION_GUARD: PASS ... prologues=17/17`;
  15 `HOOK: installed <name> @ RVA ...` lines + `HOOK: 15 detour hooks enabled`;
  `READY: CrimsonDesertAutoFishing v0.1.0 active (CatchDelayMs=350,
  WatchdogTimeoutMs=15000)`; dynamic input hook
  `INPUT_HOOK: installed vtable target=0x1432AC0E0 (RVA 0x32AC0E0)` at 22:00:45.432.
- **EVENT_SKIP outcome (harmless fallback):** the catch-event globals were invalid
  (`evtId=0x1D438D1D` > `kMaxEventId` 0x225), so the event-send path was skipped
  by the built-in validation guard (`eventSent=0` in `RESET`). The `GET_RESULT`
  forced-1 fallback (`orig=0` → forced 1) completed both catches, matching the
  user-observed immediate catch. Not a blocker; monitor if future builds rely on
  the event path for additional fish types.
- **Guard fail-closed observed live:** the ASI loader also injected the DLL into
  `crashpad_handler.exe`; the guard refused it
  (`REFUSED: executable profile mismatch: main module loaded at 0x7FF6A4740000,
  expected fixed base 0x140000000; no hooks installed`) — harmless.
- **Evidence archive:** `session-state \…\files\qa\in-game-smoke-test-2026-12-28.log` (local-only; copy of the 4,701-byte `bin64\CrimsonDesertAutoFishing.log`; contains local paths — do not post publicly).
- **Coverage vs matrix:** validates launch/guard/hook install/READY, A1 (normal
  catch, minigame skipped) and part of A4 (2 consecutive catches). Still open on
  diagnostics (optional): A2 cancel, A3 escape/timer, A5 config `Enabled=0`/clamps,
  A6 wrong-EXE refusal in-game, A7 alt-tab/loading. The rebuilt v2.07.03 diagnostics
  build (`8C6C…`) has not been smoke-tested separately (same code + version bump).

### Consumer regression investigation & reset-liveness fix — PASS (2026-12-28)

- **Failure observed (twice):** after replacing the tested diagnostics build with
  the zero-log consumer build, the minigame started and the fish was not caught.
  A diagnostics run (`8C67…`) proved the guard, hooks and input hook were healthy
  (`VERSION_GUARD: PASS` 17/17, 15/15 `HOOK: installed`, `HOOK: 15 detour hooks
  enabled`, `READY`, `INPUT_HOOK: installed vtable target=0x1432AC0E0`), but
  during both attempts the game ticked `CATCH_ING` (p2_flag=1) interleaved every
  ~14 ms with `DEFAULT` / `LURE_WAIT_NPC` handlers: 505 `ARM: CATCH_ING` each
  wiped by a following `RESET` (`armedFor` max 31 ms < 350 ms), so
  `GET_RESULT`/`CHECK_SUCCESS` forcing never ran (no `CATCH:` lines, no event,
  no watchdog). Root cause: the reset-on-any-state-handler policy was fragile
  when the game polls other state handlers during the catch; the E991 smoke test
  ran at a spot where no interleaved handler ticks occurred (single fishing
  gimmick vs >1 at the camp spot).
- **Fix (both profiles, same source):** reset-liveness guard — `NoteCatchIngTick()`
  on every `CATCH_ING` call with `kCatchLiveWindowMs = 250`; all 10 state-handler
  resets go through `ResetFromHandler()` (ignored while armed and a `CATCH_ING`
  tick was seen ≤250 ms ago); unconditional `Reset()` only on `CATCH_ING` flag==2,
  `NATURAL_CATCH`, and watchdog. Diagnostics add rate-limited `PROBE:` /
  `RESET ignored:` lines; the consumer compiles them out. Automated verification:
  `check_source` PASS (34), `verify_artifact` consumer PASS (33) / diagnostics
  PASS (34), `check_consumer_runtime` PASS (7), `check_build_compat` PASS (24,
  17/17); harness (`session-state \…\files\qa\qa_harness_full.py`) PASS on both
  profiles (worker E2E 15/15 hooks, detours, interleaved-tick scenario forced 1,
  `flag==2` immediate disarm, quiet-then-CANCEL disarm, live-CANCEL ignored,
  tamper-negative 0/15 fail-closed, zero files for consumer).
- **User result on liveness-fix diagnostics `A8689BBF…925F` (+ INI) — PASS:**
  three catches in one session (23:20:09, 23:21:48, 23:22:36 local). Each:
  `ARM: CATCH_ING p2_flag=0` → `RESET ignored: DEFAULT / LURE_WAIT_NPC
  (CATCH_ING live 0–16 ms …)` → `CATCH: GET_RESULT forced 1 (orig=0)
  elapsed=359ms` → `[WARN] EVENT_SKIP: invalid catch event data
  (evtId=0x1D438D1D evtValBits=0x104); skipped` (same harmless fallback as
  E991) → `RESET: CATCH_ING_STATE2 armedFor=359ms eventSent=0`. Startup: banner
  v2.07.03, `VERSION_GUARD: PASS` (17/17), 15 hooks, `READY`, `INPUT_HOOK`
  installed; the `crashpad_handler.exe` banner was refused by the guard as
  before. No `WATCHDOG`; log clean (70 lines, 7,728 bytes).
- **Evidence archive:** `session-state \…\files\qa\liveness-fix-success-2026-12-28.log`
  (local-only; contains local paths — do not post publicly). Superseded
  failure-test log: `session-state \…\files\qa\diagnostics-8C67-failure-test-2026-12-28.log`
  (local-only; same handling).

### Preconditions

- [ ] Game is build **2.07.03 / EXE 1.0.0.4090** (`CrimsonDesert.exe` → Properties →
      Details → File version `1.0.0.4090`). Run `python tools\check_build_compat.py`
      and confirm PASS.
- [ ] Back up your save files.
- [ ] Remove, rename, or disable **all other fishing mods** from `bin64`
      (Fishbane, Demi's Easy Fishing, Auto Fishing / `InstantFishingTrial.asi`,
      `InstantFishingFixed.asi`, and any other `*fish*.asi`). Only one fishing mod
      may be active at a time.
- [ ] ASI loader is present: `C:\SteamLibrary\steamapps\common\Crimson Desert\bin64\winmm.dll`
      (Ultimate ASI Loader). Do not replace or overwrite it.
- [ ] `dist\diagnostics\CrimsonDesertAutoFishing.asi` and
      `dist\diagnostics\CrimsonDesertAutoFishing.ini` exist and pass the automated
      checks (diagnostics profile). Remove any consumer ASI from `bin64` first —
      never install both profiles at once.

### Install steps (Profile A only)

1. Close the game.
2. Copy `dist\diagnostics\CrimsonDesertAutoFishing.asi` and
   `dist\diagnostics\CrimsonDesertAutoFishing.ini` into
   `C:\SteamLibrary\steamapps\common\Crimson Desert\bin64\`. Remove any consumer
   ASI first — never install both profiles at once.
3. Launch the game, then open
   `C:\SteamLibrary\steamapps\common\Crimson Desert\bin64\CrimsonDesertAutoFishing.log`.
   Confirm: version banner (`CrimsonDesertAutoFishing v2.07.03`), `VERSION_GUARD: PASS`,
   15 `HOOK: installed <name> @ RVA ...` lines plus
   `HOOK: 15 detour hooks enabled ...`, and `READY: ... active`. If the log is
   absent or says `REFUSED`, stop and use the bug-report template below.

### Scenarios (Profile A: A1–A7)

The mod only activates **after the player manually hooks a fish**; cast and hook
are always manual (v0.1.0 and v2.07.03).

| # | Scenario | Steps | Expected result | What to report if it fails |
| --- | --- | --- | --- | --- |
| A1 | Normal cast / wait / bite / hook | Cast (hold LT/L2, release) → wait for bite → manually hook (RT/R2 or right-click). | Reel/struggle minigame is skipped after `CatchDelayMs` (~350 ms); fish is caught and added to inventory; no crash. Log shows `ARM: CATCH_ING`, then a forced catch via `GET_RESULT forced 1 ...` or `CHECK_SUCCESS forced 1 ...` (optionally `CATCH: event sent ...`; the 2026-12-28 run logged `EVENT_SKIP` and still completed via the `GET_RESULT` fallback) and a `RESET: ...` line. | Log excerpt from `ARM` through `RESET`; whether catch was delivered to inventory; screenshot of result. |
| A2 | Cancel during catch / pull away | Hook a fish; during the ~350 ms settle window cancel (back/B/ESC) or pull away / move so the line breaks. | No stuck state; returns to idle; next cast works normally. Log shows a reset reason (`RESET: CANCEL`, `RESET: CASTING`, `RESET: DEFAULT`, or `WATCHDOG: ... auto-reset`) and no late forced catch. | Log excerpt; exact input used and timing; whether next cast worked. |
| A3 | Fish escapes / timer | Cast and hook, then deliberately let the fish escape (do nothing / wait out the minigame timer). Also try letting a bite time out before hooking. | Escape resolves normally; next cast/hook works. If the armed state was left over, `WATCHDOG` auto-resets after `WatchdogTimeoutMs` (default 15 s). No stuck state. | Log excerpt including any `WATCHDOG` line; how the fish was lost; whether recast worked. |
| A4 | Multiple catches in a row | Catch 5–10 fish consecutively with scenario A1. | Every catch skips the reel minigame consistently; one forced-catch `CATCH:` line per fish; no duplicate catches, no stuck state, no log flooding. | Count of fish attempted vs. skipped; log excerpt around any failed catch. |
| A5 | Config `Enabled=0` (vanilla behavior) | Close game; set `Enabled=0` in `CrimsonDesertAutoFishing.ini`; relaunch; hook a fish. Then test malformed values: `CatchDelayMs=99999`, `WatchdogTimeoutMs=5`, `LogCatch=maybe`. | With `Enabled=0`: log says `INIT: disabled by configuration ... no hooks installed`; the reel minigame behaves exactly like vanilla. Out-of-range values are clamped (`CatchDelayMs` → 5000, `WatchdogTimeoutMs` → 1000) with `CONFIG: ... clamped` warnings; invalid booleans log `CONFIG: invalid value ... using default`. No crash. | INI contents used; log lines for config clamp/disable; whether hooks were installed (`HOOK:` lines present?). |
| A6 | Wrong / updated EXE | After a game update (or on any EXE other than 1.0.0.4090), launch the game with the mod installed. Do **not** modify `CrimsonDesert.exe`. | Log contains `REFUSED: executable profile mismatch (...)`; no `HOOK: installed` lines; game runs normally with vanilla fishing; no crash. `tools\check_build_compat.py` fails on that EXE. | Full `REFUSED` log line and first 20 log lines; EXE file version; `Get-FileHash` SHA-256; game build number. |
| A7 | Alt-tab / loading / mount toggles | While idle and while a fish is hooked: alt-tab out and back, open map/inventory, fast-travel/load a save, mount and dismount a horse, enter/exit a town or cutscene. | No crash, no stuck state, no infinite `WATCHDOG`/`INPUT_HOOK` spam; fishing still works afterwards (repeat scenario A1). | Action that triggered the issue; last 50 log lines; whether fishing recovered afterwards. |

Profile A log location:
`C:\SteamLibrary\steamapps\common\Crimson Desert\bin64\CrimsonDesertAutoFishing.log`
(INI: `CrimsonDesertAutoFishing.ini` in the same folder). Both files exist **only**
with the diagnostics build. Privacy reminder: logs contain local install paths —
share only privately with maintainers; do not post publicly.

### Profile A sanity checklist after the session

- [ ] Scenarios A1–A4 pass without a crash or stuck fishing state.
- [ ] Scenario A5 shows vanilla behavior with `Enabled=0` and clamped values with warnings.
- [ ] Scenario A6 logs `REFUSED: executable profile mismatch` and does not crash.
- [ ] Scenario A7 passes; log has no runaway spam.
- [ ] Log contains version banner, `VERSION_GUARD: PASS`, 15 `HOOK: installed` lines
      (plus `HOOK: 15 detour hooks enabled ...`), and `READY: ... active`.

## 5. Manual test matrix — Profile B: Consumer release build

The consumer build is **one file**: `dist\CrimsonDesertAutoFishing.asi`. It must not
need or create an INI or a log. Verification is the catch itself: cast and hook
remain manual, and the reel/struggle minigame is skipped automatically (~350 ms
after hook). There is no menu, hotkey, toggle, or indicator.

### Preconditions & clean `bin64` check

- [ ] Game is build **2.07.03 / EXE 1.0.0.4090**; `python tools\check_build_compat.py` PASS.
- [ ] Consumer artifact passes `python tests\verify_artifact.py` (consumer profile)
      and `python tests\check_source.py`; record size + SHA-256 in section 7.
- [ ] Save files backed up. Single-player / offline use only; do not modify `CrimsonDesert.exe`.
- [ ] ASI loader present: `...\Crimson Desert\bin64\winmm.dll` (for example Ultimate
      ASI Loader). The mod does not ship or install a loader.
- [ ] Close the game. Remove **all other fishing ASIs** and any old mod files from
      `bin64`: Fishbane, Demi's Easy Fishing, Auto Fishing (`InstantFishingTrial.asi`),
      `InstantFishingFixed.asi`, any `*fish*.asi`, and any previous
      `CrimsonDesertAutoFishing.asi`, `.ini`, `.log`, or diagnostics-build files.
      Only one fishing mod may be installed at a time.
- [ ] Confirm `bin64` contains **no** `CrimsonDesertAutoFishing.ini` and **no**
      `CrimsonDesertAutoFishing.log` before installing.
- [ ] Copy **only** `dist\CrimsonDesertAutoFishing.asi` into `bin64` (no INI).

### Zero-file-activity / zero-log check (first and second launch)

Snapshot `bin64` before launch, after launch 1, and after launch 2. Save the CSVs
outside `bin64` (the Desktop example below is just a suggestion):

```powershell
$bin = "C:\SteamLibrary\steamapps\common\Crimson Desert\bin64"
function Snap([string]$name) {
    Get-ChildItem $bin -File | Sort-Object Name |
        Select-Object Name,Length,LastWriteTimeUtc |
        Export-Csv (Join-Path $env:USERPROFILE "Desktop\$name.csv") -NoTypeInformation
}
Snap "bin64_before"
# Launch the game, sit at the main menu ~15 s (let the version guard finish), exit.
Snap "bin64_after1"
# Launch a second time and exit.
Snap "bin64_after2"
Compare-Object (Import-Csv "$env:USERPROFILE\Desktop\bin64_before.csv") `
               (Import-Csv "$env:USERPROFILE\Desktop\bin64_after1.csv") `
               -Property Name,Length,LastWriteTimeUtc
Compare-Object (Import-Csv "$env:USERPROFILE\Desktop\bin64_before.csv") `
               (Import-Csv "$env:USERPROFILE\Desktop\bin64_after2.csv") `
               -Property Name,Length,LastWriteTimeUtc
Test-Path "$bin\CrimsonDesertAutoFishing.log"   # must be False
Test-Path "$bin\CrimsonDesertAutoFishing.ini"   # must be False
```

- Expected: both `Compare-Object` calls print **nothing** (same file list, sizes,
  and mtimes across both launches); `.log` and `.ini` do not exist after either
  launch; no other mod-created files anywhere.
- If the game itself writes to `bin64` (e.g. its own logs/config), do one control
  launch **without** the ASI, note what the game natively touches, and confirm the
  mod adds zero files/writes beyond that.
- Optional (Sysinternals Process Monitor): filter `Process Name is
  CrimsonDesert.exe` and `Path contains CrimsonDesertAutoFishing`; confirm no
  create/write events for `CrimsonDesertAutoFishing.log`/`.ini` and no open handle
  to either. (The ASI loader reading the ASI at launch is expected.)
- Optional (Process Explorer): after startup, confirm the init worker thread has
  exited and no EXE/version-guard handle remains open.

### Functional scenarios (Profile B: C1–C8)

| # | Scenario | Steps | Expected result |
| --- | --- | --- | --- |
| C1 | First catch / automatic activation | Launch with only the consumer ASI installed; cast manually → wait for bite → manually hook. | Reel/struggle minigame skipped ~350 ms after hook; fish caught and delivered to inventory. No menu/hotkey/indicator exists or is needed. |
| C2 | 5–10 consecutive catches | Repeat C1 5–10 times. | Every catch skips the minigame consistently; one fish per catch; no duplicate catches, no stuck state. |
| C3 | Cancel / pull away during catch | Hook, then during the settle window cancel or pull away / break the line. | No stuck state; returns to idle; next cast works. |
| C4 | Fish escapes / timer | Hook, then let the fish escape or wait out the minigame timer; also let a bite time out before hooking. | Escape resolves normally; next cast/hook works; watchdog (15 s) auto-resets any stale armed state. |
| C5 | Game restart | Exit the game completely, relaunch, repeat C1. | Mod activates automatically again; no config/INI needed; zero-file-activity still holds. |
| C6 | Alt-tab / loading / mount toggles | While idle and while a fish is hooked: alt-tab, open map/inventory, fast-travel/load, mount/dismount, enter/exit town or cutscene. | No crash, no stuck state; fishing still works afterwards (repeat C1). |
| C7 | Wrong / updated build (fail-closed) | Do **not** modify `CrimsonDesert.exe`. On the supported build, `tools\check_build_compat.py` passes and C1 works. After a game patch, `check_build_compat.py` fails; the mod must silently do nothing. Guard logic is proven on the diagnostics build (A6) from the same `VerifyGameProfile` source path. | On mismatch: no crash, vanilla fishing, zero files created. On current build: C1 works. |
| C8 | Uninstall | Close the game; delete only `CrimsonDesertAutoFishing.asi` from `bin64` (plus any leftover `.ini`/`.log` from older/test builds if present). Relaunch. | Game launches; fishing is vanilla; `bin64` contains no mod files; no registry entries, network access, or saved state to clean. |

Conflict warning: do not run any other fishing ASI alongside this mod — they hook
the same fishing functions.

### Profile B sanity checklist

- [ ] Zero-file-activity: no `.log`/`.ini`, no new or modified files in `bin64` across two launches.
- [ ] C1–C6 pass on 2.07.03 / 1.0.0.4090.
- [ ] C7: `check_build_compat.py` PASS on supported build; mismatch behavior documented (silent vanilla, no crash).
- [ ] C8: uninstall removes only the mod file.
- [ ] No in-game menu, hotkey, toggle, or indicator; no unexpected network/registry activity.

### User consumer retest — PASS (2026-12-28)

- **Tested artifact:** final consumer in `bin64` — `CrimsonDesertAutoFishing.asi`
  184,832 bytes, SHA-256
  `349D8BFC9C45C34EC1DC5858C370AE3193B98B847633B1D7613BAD618A300D2E`, no INI
  (zero-config/zero-log build).
- **User result: PASS.** In a real game session (2026-12-28 ~23:38–23:42 local)
  the user cast, hooked fish and reported catches succeeded with the minigame
  skipped (zero-log build, so no in-game log exists by design; behavior is
  user-confirmed).
- **Zero-file/zero-config check after the session:** recursive `bin64` scan shows
  **only** `CrimsonDesertAutoFishing.asi` for our mod — no
  `CrimsonDesertAutoFishing.ini`, no `CrimsonDesertAutoFishing.log`, no
  `.bak`/renamed copies. Other files modified during the session were other
  mods' logs and ReShade files only.
- **Coverage vs matrix:** validates automatic activation, C1 (normal catch,
  minigame skipped) and repeated catches (C2) plus the zero-file-activity gate
  after real play. Still optional/unchecked on the consumer: C3 cancel, C4
  escape/timer, C6 alt-tab/loading/mount, C7 live refusal (covered by guard logic
  via A6/diagnostics), C8 uninstall; resource-profile (CPU/RAM/IO) measurement
  remains a release note item if requested.

## 6. Bug-report template

```markdown
### Versions / environment
- Game build (e.g. 2.07.03):
- CrimsonDesert.exe file version (Properties -> Details, e.g. 1.0.0.4090):
- EXE SHA-256 (`Get-FileHash "C:\SteamLibrary\steamapps\common\Crimson Desert\bin64\CrimsonDesert.exe" -Algorithm SHA256`):
- Mod profile: consumer (`CrimsonDesertAutoFishing.asi`, no INI/log) / diagnostics build (`dist\diagnostics\...`)
- Mod version / artifact SHA-256 (from release notes or `Get-FileHash` on the ASI, if known):
- ASI loader / other ASI mods present in `bin64` (include `winmm.dll` version):

### Steps to reproduce
1.
2.
3.

### Expected vs actual
- Expected:
- Actual:

### Diagnostics
- Log: **do not attach full logs by default.** Logs exist only in the diagnostics
  build — attach an excerpt (last ~50 lines) only if you are using the diagnostics
  build and a maintainer asked for it. Diagnostics logs contain local install paths;
  review before sharing and do not post full logs publicly.
- Consumer build: no log file exists — do not look for or attach one.
- Diagnostics INI (if you changed keys):
- Reproducible: always / sometimes / once
- Fishing spot / mount / quest fishing:
- Screenshot or video:
```

## 7. Artifact record & automated baseline

Final **v2.07.03** dual-profile build (reset-liveness fix) verified **2026-12-28 22:25 UTC**. Re-run the
section 2 commands whenever an artifact changes; SHA-256 changes on every rebuild
(the PE timestamp is hashed), so record the exact hash of the artifact you tested.

| Artifact | Profile | Size (bytes) | SHA-256 | Verified (UTC) | Automated checks |
| --- | --- | --- | --- | --- | --- |
| `dist\CrimsonDesertAutoFishing.asi` | **B — Consumer (v2.07.03)** | 184,832 | `349D8BFC9C45C34EC1DC5858C370AE3193B98B847633B1D7613BAD618A300D2E` | 2026-12-28 22:25 UTC | `check_build_compat`: PASS (24 checks); `verify_artifact` consumer: PASS (33 passed); `check_source`: PASS (34 passed); `check_consumer_runtime`: PASS (7 passed); QA harness (worker E2E, detours, reset-race A–G, tamper-negative, zero files): PASS |
| `dist\CrimsonDesertAutoFishing.ini` | **B — Consumer** | must not exist | — | 2026-12-28 22:25 UTC | packaging check: PASS (`dist\` root has only the consumer ASI among mod artifacts) |
| `dist\diagnostics\CrimsonDesertAutoFishing.asi` | **A — Diagnostics (v2.07.03)** | 218,624 | `A8689BBFCF0BC38D7A2A9988ED824F78647773EB142619EF7FC1FCCEA787925F` | 2026-12-28 22:25 UTC | `verify_artifact --profile diagnostics`: PASS (34 passed); `check_source`: PASS (34 passed); QA harness: PASS |
| `dist\diagnostics\CrimsonDesertAutoFishing.ini` | **A — Diagnostics (v2.07.03)** | 1,011 | `A7F17575D8A5617D31DCEEDBC8307AFE42C00BD1BB9E551AF4947F16B69314E0` | 2026-12-28 22:25 UTC | diagnostics INI defaults + banner `v2.07.03` check in verifier: PASS (shipped with diagnostics build only) |

Consumer zero-log/zero-config audit on the final v2.07.03 artifact: pinned
CRT-inherent write-ish imports unchanged (`WriteFile`, `FlushFileBuffers`,
`WriteConsoleW` only; no other write/create/delete API), read-only version-guard
imports present (`CreateFileW`, `ReadFile`, `GetFileSizeEx`, `CloseHandle`), no
log/INI/config/probe strings, 17/17 prologues, EXE SHA-256 constant present;
`check_consumer_runtime.py` PASS (separate host process; zero files
created/modified).

### In-game smoke test status

- **PASS — pre-bump diagnostics build `E991…` (v0.1.0):** user in-game smoke test
  on 2026-12-28 between 22:04:37 and 22:05:29 local (2 consecutive catches; full
  evidence in §4). Historical; predates the 2.07.03 version bump and the
  dual-profile split.
- **Root-cause evidence — diagnostics `8C67…`:** guard/hooks/input hook healthy;
  reset handlers wiped the arm every tick (see §4). Not a working build.
- **PASS — reset-liveness-fix diagnostics `A868…` (v2.07.03):** user-confirmed
  in-game at the camp spot; 3 catches, `RESET ignored` lines + `GET_RESULT
  forced 1 (orig=0) elapsed=359ms` (see §4). Final diagnostics build.
- **PASS — final consumer `349D…` (v2.07.03, installed in `bin64`):** user
  in-game retest on 2026-12-28 ~23:38–23:42 local — catches succeeded
  (minigame skipped); post-session `bin64` contains only
  `CrimsonDesertAutoFishing.asi` (no `.ini`/`.log`, zero files created). See §5.
  Remaining optional manual coverage: C3/C4/C6/C8, resource-profile note.

### Historical / superseded artifacts (not for distribution)

- **Pre-liveness-fix consumer builds (superseded; failed in-game due to the
  reset-liveness bug, not a split/hardening regression):** `73B3…`
  (`73B3323D…7894`, 184,320 B — first 2.07.03 consumer), `08CEFB3B…68F0`
  (184,320 B — code-identical rebuild), `778C7DFB…B8D0` (184,832 B — guard/hook
  install bounded-retry hardening, still failed in-game).
- **Pre-liveness-fix diagnostics builds (superseded):** `8C6C4B6A…FB91`
  (217,088 B, never smoke-tested), `B3AAB55C…F9C6` (217,600 B, retry hardening),
  `8C6769E5…925F` (218,624 B — failure-test build; log archived as
  `session-state \…\files\qa\diagnostics-8C67-failure-test-2026-12-28.log`,
  local-only).

- **Smoke-tested pre-split diagnostics build:** `CrimsonDesertAutoFishing.asi`
  216,576 bytes, SHA-256
  `E9914E39C1AA3CAD034FCD4A9614C15F782007A8A3AA9714683AE02E466E63C7` (v0.1.0) +
  726-byte INI
  `B6FC848E5A049F8A287988EFD17CEE51E8C485EB5A58695879D8D300CA1E51EC`.
  Passed the user's in-game smoke test (see §4) and earlier pre-split automated
  checks (`check_build_compat` 24, `verify_artifact` 30, `check_source` 23).
  Installed in `bin64` and not modified by verification; must not be distributed
  to customers.
- **Pre-bump dual-profile artifacts (superseded by the v2.07.03 rebuild; not
  smoke-tested):** consumer 184,320
  `B94ACE93146EF642746BA8312DCBCAEC9D6289B847B1DE70D0F85F52103BE101`;
  diagnostics 217,088
  `EC317185FE379ACBDA6A6AEAAAD74CB80860197680337D256C4F42BFC39E1119`
  + INI 1,009
  `221D867724A5506B06BE2FB132DB723D4408A0B1781FA03E93FE4601C1633B0B`.
  All passed automated checks on 2026-12-28 20:41 UTC; superseded by the version
  bump to 2.07.03.

### Manual test status

| Profile / artifact | Manual test | Status |
| --- | --- | --- |
| A — Diagnostics `E991…` (v0.1.0) | Smoke test: launch/guard/hooks/READY, A1 normal catch, 2 consecutive catches (part of A4) | **PASS** — user, 2026-12-28 22:04–22:05 local (§4) |
| A — Diagnostics v2.07.03 `8C67…` (failure-test build) | Diagnose consumer non-working report | Log classified: reset-liveness root cause, guard/hooks healthy (§4) |
| A — Diagnostics v2.07.03 `A868…` (final, liveness fix) | Smoke test at camp spot: 3 catches, minigame skipped | **PASS** — user, 2026-12-28 23:20–23:22 local (§4) |
| B — Consumer v2.07.03 `349D…` (final, installed in `bin64`) | Section 5: real-play catches (C1/C2) + zero-file/zero-config check | **PASS** — user, 2026-12-28 ~23:38–23:42 local; only the ASI in `bin64`, no `.ini`/`.log` (§5) |
| A — Remaining diagnostics scenarios (A2, A3, A5, A6, A7) | Cancel, escape/timer, config/clamps, wrong-EXE refusal, alt-tab | Pending user (diagnostics only; optional) |
