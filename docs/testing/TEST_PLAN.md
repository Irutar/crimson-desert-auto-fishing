# Test Plan — Crimson Desert Auto-Fishing v0.1.0

Target profile: **Crimson Desert build 2.07.03 / EXE 1.0.0.4090**, `bin64\CrimsonDesert.exe`
(size 326,183,832 bytes, SHA-256
`0B51531CCD56E3699C6AEE3101171CA3379A506ED5857308C35D35FB7859FE1E`).

## 1. Automated checks (run from the repository root)

Prerequisites: Python 3.11+ with `pefile` installed (`pip install pefile`); the
game EXE at its default Steam path (or pass an explicit path to the compat check).

```powershell
python tools\check_build_compat.py      # optional: [path\to\CrimsonDesert.exe]
python tests\verify_artifact.py         # optional: [path\to\CrimsonDesertAutoFishing.asi], default dist\CrimsonDesertAutoFishing.asi
python tests\check_source.py            # optional: --src PATH (default src)
```

All three commands must exit `0` and print `RESULT: PASS`. Any `[FAIL]` line is a
release blocker.

| Command | What it verifies |
| --- | --- |
| `tools\check_build_compat.py` | Game EXE size, SHA-256, PE header profile (AMD64, ImageBase, TimeDateStamp, SizeOfImage), and all 17 verified 16-byte prologues at their RVAs. |
| `tests\verify_artifact.py` | ASI exists; PE32+ x64 DLL; only export is `InitializeASI` (no MinHook/internal exports); imports allowlisted (`KERNEL32`, `bcrypt`, CRT companions) with no network/registry/injection/persistence/URL-download functions; no `http://`/`https://`/URL/token strings; embedded EXE SHA-256 constant present; all 17 hook-target prologues embedded; prints file size and SHA-256. |
| `tests\check_source.py` | `CHECK_SUCCESS` RVA is `0x14C1C00` and wired to `MH_CreateHook`; `0x14C1C50` never used in code (comment mentions allowed); all verified hook/call RVAs and prologues present; `InitializeASI` export; hook ABI signatures; event validation; dynamic input hook target validation; watchdog/state arm-reset wiring; config keys/defaults/clamps; log wiring; fail-closed version guard order; forbidden APIs/headers/URLs absent. |

## 2. Static review checks (architect cross-check)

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
  `0xFFFF` descriptor are initialized before sending; per-catch logging uses
  `TryClaimCatchLog` so at most one `CATCH:` line is emitted at INFO level.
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
  and all 17 prologues; on any mismatch it logs
  `REFUSED: executable profile mismatch (...)` and returns without installing hooks.
  `InstallFishingHooks` failure removes created hooks and uninitializes MinHook.
- **INI clamp**: `CatchDelayMs` clamped to `0..5000` (default `350`);
  `WatchdogTimeoutMs` clamped to `1000..120000` (default `15000`); invalid values
  log a warning and fall back to defaults; missing INI is created with defaults;
  `Enabled=0` (or `SkipStruggle=0`) installs no hooks; unknown keys warn; malformed
  or oversized INI never crashes.
- **Log behavior**: append-only `CrimsonDesertAutoFishing.log` beside the ASI in
  `bin64`; flushed lines with local timestamp and level; per-frame messages use
  `LogWriteRateLimited`; debug lines only with `VerboseLog=1`; `LogCatch` gates the
  per-catch `CATCH:` lines; armed/reset/watchdog/refused transitions are each logged
  once per catch (no log spam, no secrets).

## 3. Manual in-game test matrix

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
- [ ] `dist\CrimsonDesertAutoFishing.asi` and `dist\CrimsonDesertAutoFishing.ini`
      exist and pass the automated checks.

### Install steps

1. Close the game.
2. Copy `dist\CrimsonDesertAutoFishing.asi` and `dist\CrimsonDesertAutoFishing.ini`
   into `C:\SteamLibrary\steamapps\common\Crimson Desert\bin64\`.
3. Launch the game, then open
   `C:\SteamLibrary\steamapps\common\Crimson Desert\bin64\CrimsonDesertAutoFishing.log`.
   Confirm the banner (`CrimsonDesertAutoFishing v0.1.0`), `VERSION_GUARD: PASS`,
   `HOOK: ... installed` lines, and `READY: ... active`. If the log is absent or
   says `REFUSED`, stop and use the bug-report template below.

### Scenarios

The mod only activates **after the player manually hooks a fish**; cast and hook
are always manual in v0.1.0.

| # | Scenario | Steps | Expected result | What to report if it fails |
| --- | --- | --- | --- | --- |
| 1 | Normal cast / wait / bite / hook | Cast (hold LT/L2, release) → wait for bite → manually hook (RT/R2 or right-click). | Reel/struggle minigame is skipped after `CatchDelayMs` (~350 ms); fish is caught and added to inventory; no crash. Log shows `ARM: CATCH_ING`, `CATCH: event sent ...`, `CATCH: CHECK_SUCCESS forced 1 ...` / `GET_RESULT forced 1 ...`, `RESET: NATURAL_CATCH`. | Log excerpt from `ARM` through `RESET`; whether catch was delivered to inventory; screenshot of result. |
| 2 | Cancel during catch / pull away | Hook a fish; during the ~350 ms settle window cancel (back/B/ESC) or pull away / move so the line breaks. | No stuck state; returns to idle; next cast works normally. Log shows a reset reason (`RESET: CANCEL`, `RESET: CASTING`, `RESET: DEFAULT`, or `WATCHDOG: ... auto-reset`) and no late forced catch. | Log excerpt; exact input used and timing; whether next cast worked. |
| 3 | Fish escapes / timer | Cast and hook, then deliberately let the fish escape (do nothing / wait out the minigame timer). Also try letting a bite time out before hooking. | Escape resolves normally; next cast/hook works. If the armed state was left over, `WATCHDOG` auto-resets after `WatchdogTimeoutMs` (default 15 s). No stuck state. | Log excerpt including any `WATCHDOG` line; how the fish was lost; whether recast worked. |
| 4 | Multiple catches in a row | Catch 5–10 fish consecutively with scenario 1. | Every catch skips the reel minigame consistently; exactly one `CATCH:` block per fish; no duplicate events, no stuck state, no log flooding. | Count of fish attempted vs. skipped; log excerpt around any failed catch. |
| 5 | Config `Enabled=0` (vanilla behavior) | Close game; set `Enabled=0` in `CrimsonDesertAutoFishing.ini`; relaunch; hook a fish. Then test malformed values: `CatchDelayMs=99999`, `WatchdogTimeoutMs=5`, `LogCatch=maybe`. | With `Enabled=0`: log says `INIT: disabled by configuration ... no hooks installed`; the reel minigame behaves exactly like vanilla. Out-of-range values are clamped (`CatchDelayMs` → 5000, `WatchdogTimeoutMs` → 1000) with `CONFIG: ... clamped` warnings; invalid booleans log `CONFIG: invalid value ... using default`. No crash. | INI contents used; log lines for config clamp/disable; whether hooks were installed (`HOOK:` lines present?). |
| 6 | Wrong / updated EXE | After a game update (or on any EXE other than 1.0.0.4090), launch the game with the mod installed. Do **not** modify `CrimsonDesert.exe`. | Log contains `REFUSED: executable profile mismatch (...)`; no `HOOK: installed` lines; game runs normally with vanilla fishing; no crash. `tools\check_build_compat.py` fails on that EXE. | Full `REFUSED` log line and first 20 log lines; EXE file version; `Get-FileHash` SHA-256; game build number. |
| 7 | Alt-tab / loading / mount toggles | While idle and while a fish is hooked: alt-tab out and back, open map/inventory, fast-travel/load a save, mount and dismount a horse, enter/exit a town or cutscene. | No crash, no stuck state, no infinite `WATCHDOG`/`INPUT_HOOK` spam; fishing still works afterwards (repeat scenario 1). | Action that triggered the issue; last 50 log lines; whether fishing recovered afterwards. |

Log location for every scenario:
`C:\SteamLibrary\steamapps\common\Crimson Desert\bin64\CrimsonDesertAutoFishing.log`
(the same folder as the ASI). The INI is `CrimsonDesertAutoFishing.ini` in that
same folder.

### Quick sanity checklist after the session

- [ ] Scenarios 1–4 pass without a crash or stuck fishing state.
- [ ] Scenario 5 shows vanilla behavior with `Enabled=0` and clamped values with warnings.
- [ ] Scenario 6 logs `REFUSED: executable profile mismatch` and does not crash.
- [ ] Scenario 7 passes; log has no runaway spam.
- [ ] Log contains version banner, `VERSION_GUARD: PASS`, 15 `HOOK: installed` lines
      (plus `HOOK: 15 detour hooks enabled ...`), and `READY: ... active`.

## 4. Bug-report template

```markdown
### Versions / environment
- Game build (e.g. 2.07.03):
- CrimsonDesert.exe file version (Details tab, e.g. 1.0.0.4090):
- EXE SHA-256 (`Get-FileHash "C:\SteamLibrary\steamapps\common\Crimson Desert\bin64\CrimsonDesert.exe" -Algorithm SHA256`):
- Mod version (log banner, e.g. CrimsonDesertAutoFishing v0.1.0):
- Other ASI mods / ASI loader in bin64 (`winmm.dll` version):

### INI used
(copy `bin64\CrimsonDesertAutoFishing.ini`, or list the keys you changed)

### Steps to reproduce
1.
2.
3.

### Expected vs actual
- Expected:
- Actual:

### Log excerpt
Paste the last ~50 lines of
`C:\SteamLibrary\steamapps\common\Crimson Desert\bin64\CrimsonDesertAutoFishing.log`
(attach the full file if possible; keep `REFUSED`, `WATCHDOG`, `RESET`, and `CATCH` lines).

### Extra
- Reproducible: always / sometimes / once
- Fishing spot / mount / quest fishing:
- Screenshot or video:
```

## 5. Latest automated baseline

Recorded 2026-12-28 on the built artifact (re-run the commands above after every rebuild):

| Check | Result |
| --- | --- |
| `tools\check_build_compat.py` | PASS — 24 checks; 17/17 prologues match EXE 1.0.0.4090 |
| `tests\verify_artifact.py` (`dist\CrimsonDesertAutoFishing.asi`, 216,576 bytes, SHA-256 `E9914E39C1AA3CAD034FCD4A9614C15F782007A8A3AA9714683AE02E466E63C7`; `dist\CrimsonDesertAutoFishing.ini` 726 bytes) | PASS — 30 checks; export `InitializeASI` only; imports `KERNEL32.dll` (97) + `bcrypt.dll` (7); 17/17 prologues matched; SHA-256 constant present |

> Note: the artifact SHA-256 includes the PE timestamp, so identical-size rebuilds
> produce a new hash. The hash above is the verified final build; after any rebuild
> re-run the commands above and refresh this row.
| `tests\check_source.py` (15 files under `src`) | PASS — 23 checks |

Manual in-game scenarios (section 3) remain **to be executed by the user**; there is
no in-game result yet.
