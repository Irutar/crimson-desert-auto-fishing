# Acceptance Criteria — v0.1.0

Testable checklist for issue #3/#4/#6 sign-off. Each item is `[ ]` pass/fail;
a release requires every mandatory item (all except "manual") verified on
game build 2.07.03 / EXE 1.0.0.4090 before tagging.

## A. Build (automated)

- [ ] `scripts/build-mod.bat` builds `dist\CrimsonDesertAutoFishing.asi` from a clean tree
      with only MSVC x64 + Windows SDK; no package manager, no network.
- [ ] Build exits 0 from a clean tree; compiler warnings reviewed (target
      `/W4` clean); MinHook sourced from `third_party/minhook` (not system).
- [ ] `dist\CrimsonDesertAutoFishing.asi` is x64 (`Machine=0x8664`), PE32+ DLL,
      static CRT, links no external MinHook DLL (`MinHook.dll` absent).
- [ ] `python tests/check_source.py` passes (22 checks) and
      `python tests/verify_artifact.py` passes (30 checks) on the final build.
- [ ] `tools/check_build_compat.py` passes against the target EXE and its
      `TARGETS` table matches `src/common.h` / `src/targets.cpp` (same RVAs and
      16-byte prologues, 17/17). Note: this tool validates the game EXE only;
      ASI exports/imports are checked separately (§B).

## B. PE exports / imports (automated)

- [ ] Only `InitializeASI` is exported (`dumpbin /exports dist\CrimsonDesertAutoFishing.asi`
      or `tests/verify_artifact.py`); no `MH_*`, no C++ mangled symbols, no
      helper exports.
- [ ] Imports are `KERNEL32.dll` (+ `bcrypt.dll` for SHA-256) only; no
      `ws2_32`, `wininet`, `winhttp`, `advapi32` registry APIs, or injection
      helpers (`dumpbin /imports` / `tests/verify_artifact.py`).
- [ ] No strings referencing URLs, HTTP, registry keys, named pipes, or
      cross-process injection APIs in the built ASI.

## C. Version guard / fail-closed (automated + manual)

- [ ] Launch on the supported EXE (SHA-256 `0B51531C…9FE1E`, size `326183832`,
      TimeDateStamp `0x6B2386B5`, SizeOfImage `0x13C1F000`) passes and logs
      `profile verified` / hook summary.
- [ ] Wrong EXE (copy renamed/different build, or path with another
      `CrimsonDesert.exe`): mod logs `REFUSED` with SHA-256 mismatch and
      installs **zero** hooks; game keeps running normally.
- [ ] Prologue mismatch test (patch one byte in a scratch copy or run
      `tools/check_build_compat.py --simulate` if supported): logs the failing
      target name/RVA and installs **zero** hooks (no partial set).
- [ ] If `CrimsonDesert.exe` module is absent (loader unit test): worker exits
      quietly without crashing; nothing written outside the log.
- [ ] `MH_Initialize`/hook failure path disables and removes all hooks and logs
      an error (code inspection + fault-injection test if available).

## D. Config defaults, creation, clamping (automated)

- [ ] Missing `CrimsonDesertAutoFishing.ini` → created next to the ASI with
      `[AutoFishing]`, `Enabled=1`, `SkipStruggle=1`, `CatchDelayMs=350`,
      `WatchdogTimeoutMs=15000`, `LogCatch=1`, `VerboseLog=0`; log records
      `created_default`.
- [ ] Invalid values (`CatchDelayMs=abc`, `Enabled=maybe`) → default + `WARN`
      line; mod still starts.
- [ ] Out-of-range (`CatchDelayMs=-5` → `0`; `CatchDelayMs=999999` → `5000`;
      `WatchdogTimeoutMs=10` → `1000`; `WatchdogTimeoutMs=999999` → `120000`)
      → clamped + `WARN` line.
- [ ] Unknown keys ignored with `WARN`; other sections ignored; `;`/`#`
      comments and CRLF/BOM handled; file > 64 KiB truncated safely.
- [ ] Unreadable file (ACL deny) → built-in defaults + `WARN`, no crash.

## E. State machine reset coverage (code review + manual)

- [ ] Reset hooks present and wired for: `HOOK_SET`, `GET_START`,
      `CONTROL_WAIT`, `CANCEL`, `CASTING`, `LURE_WAIT`, `DEFAULT`,
      `GET_START2`, `BIG_GET_START2`, `LURE_WAIT_NPC`, `CATCH_ING`
      (`stateFlag == 2`).
- [ ] `CATCH_ING` arms only on the disarmed→armed transition when
      `stateFlag != 2`, `Enabled && SkipStruggle`; repeated calls while armed
      must not refresh `startMs` or clear `eventSent`; `stateFlag == 2` resets.
- [ ] `CHECK_SUCCESS` natural success resets; `CANCEL` resets immediately.
      Forced `CHECK_SUCCESS`/`GET_RESULT` remain armed until a reset hook or
      watchdog (both may force within one catch; watchdog bounds stale state).
- [ ] All reads/writes of state are atomic; unsigned elapsed math
      (`now - startMs`) is wrap-safe.

## F. Watchdog (code review + manual)

- [ ] Watchdog disarms after `WatchdogTimeoutMs` without a completed catch and
      logs a warning with the elapsed time.
- [ ] Watchdog is checked only in tick hooks (`PULL_CHECK`/`REEL_TICK_1`/
      `GET_RESULT`) and does not spawn a thread or timer.
- [ ] After watchdog fires, a subsequent cast/`CATCH_ING` arms normally again.

## G. Correct signatures and byte/field writes (code review)

- [ ] `CHECK_SUCCESS` target is `0x14C1C00` (not `0x14C1C50`), prototype has
      **1 argument** and returns `bool`/`uint8_t`; natural success is honored.
- [ ] `PULL_CHECK` prototype takes **4th argument as `float` in XMM3** (not
      `uint64_t`), and the trampoline preserves the call exactly.
- [ ] `GET_RESULT` prototype has **2 arguments**; when forcing, returns `1`
      and writes cached byte `[*(p2+0x30)+0x90] = 1` with readable/writable
      validation before each dereference.
- [ ] `REEL_TICK_1` overrides match verified fields: `p4+0x82 = 1`,
      `p4+0x84 = (dt > 0 ? 150*dt : 4.0f)`, fish ctx `+0xD0 = 150.0f`,
      `+0xD4 = 0.5f`; `dt` read from `p3+0x24`, fish ctx from `p3+0x28`.
- [ ] Every detour calls the original through the trampoline for all
      non-forced paths; no direct calls to patched RVAs.

## H. Event validation (code review + log evidence)

- [ ] Catch event globals `0x6ED980C/0x6ED9810` are read at use time (not
      cached at init), validated (`0 < id <= 0x225`); invalid → skip
      `INIT_EVENT`/`SEND_EVENT` + warn, forced result still applies.
- [ ] Event descriptor uses `low = 0xFFFF`, `evtId` from global at desc+4,
      `evtVal` (float) from global at desc+8 (matches game call sites);
      `SEND_EVENT(target, &senderSlot, buf, 0)` with a stack slot holding `p3`
      (3rd PULL_CHECK arg), only after `INIT_EVENT`; event target
      `[*(p2+0x68)+0x58]` null-checked/validated.
- [ ] Event sent at most once per arm cycle (`eventSent` atomic), only when
      armed and delay elapsed.

## I. Input vtable hook safety (code review)

- [ ] Input manager resolved from `REEL_TICK_1` chain (`p3+0x18 → +0x20 →
      +0x28 → +0x20 → +0x10`); vtable slot `vtable[0x40/8]` read only after
      range validation.
- [ ] Dynamic target validated inside `CrimsonDesert.exe` executable range and
      not already equal to the detour before `MH_CreateHook`.
- [ ] Installed **once** (atomic exchange/CAS) and never re-targeted; failure
      leaves the game untouched and is logged.
- [ ] While armed, returns `1` only for validated reel-press/reel-roll action
      IDs (`0x7011574`/`0x70114C8`, fallback hashes `0x04EAD8FC`/`0xD93D10D6`
      when globals are zero/implausible); otherwise passes through to original.
- [ ] Action globals validated as `0 < id <= 0x225`-like sanity (non-zero and
      not the sentinel `0xFFFF`/`0xFFFFFFFF`).

## J. Logging (automated + manual)

- [ ] Log path is `CrimsonDesertAutoFishing.log` next to the ASI; append-only;
      timestamped lines with level (`INFO`/`WARN`/`ERROR`/`DEBUG`).
- [ ] Startup always logs mod version, EXE path/hash result, config source,
      hook install summary (count) or refusal reason.
- [ ] Per-frame failures are rate-limited (no log flooding during a stall);
      `LogCatch=0` suppresses per-catch lines; `VerboseLog=0` suppresses
      `DEBUG` lines.
- [ ] Logger is safe to call from detours (mutex-guarded, open handle, no
      allocation in the hot path).

## K. Forbidden APIs and hygiene (automated + code review)

- [ ] No network, registry, process-open/inject, `LoadLibrary` of game
      internals, or file writes outside the mod's own INI/log.
- [ ] No heavy work inside `DllMain` (no file I/O, no MinHook, no SHA-256, no
      logging); only `DisableThreadLibraryCalls` + worker thread creation.
- [ ] `InitializeASI` is exported and idempotent; only one worker ever runs.
- [ ] No `third_party/` modifications; no new third-party code without notice.

## L. Non-modification of game, loader, and other mods (manual)

- [ ] File hashes/mtimes of `CrimsonDesert.exe`, `winmm.dll` (UAL), and all
      other files in `bin64` except the mod's own three files are unchanged
      after launch; no new files outside the mod's INI/log/ASI.
- [ ] Coexistence note present; mod does not unload/disable other ASIs.

## M. Manual in-game acceptance (verification / user, build 2.07.03)

- [ ] Install `AutoFishing.asi` + INI in `bin64`; launch; log shows profile
      verified + hooks installed; game reaches main menu without crash.
- [ ] **Cast → bite → hook:** reel minigame is skipped within
      `CatchDelayMs` (~350 ms); fish is caught; log shows event send and
      forced success; loot/reward is granted normally.
- [ ] **Cancel:** press cancel/escape during bite/catch → no forced success,
      state resets; can immediately cast again.
- [ ] **Repeated catches:** 10+ consecutive catches without restarting; no
      stuck state, no log flood, no crash.
- [ ] **Escape/recast:** cancel, change bait/rod, fast-travel/load save, then
      fish again — works; stale armed state is gone.
- [ ] **Disabled config:** `Enabled=0` → no hooks installed (log inactive),
      fishing plays normally. `SkipStruggle=0` → no hooks installed (log
      inactive), fishing plays normally.
- [ ] **Alt-tab / loading:** alt-tab during catch, loading screen, or
      opening map/menu does not crash; watchdog disarms if a catch stalls;
      next cast works.
- [ ] **Other activities:** combat, running, dialogue, quest fishing/NPC
      fishing unaffected; no inputs stuck after catch.
- [ ] **Fishbane/other fishing ASIs absent** during testing; conflicts
      documented in README.
