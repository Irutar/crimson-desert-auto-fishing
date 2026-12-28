# Acceptance Criteria — v0.1.0 (consumer release + diagnostics/test profiles)

Testable checklist for v0.1.0 sign-off on game build 2.07.03 / EXE 1.0.0.4090.
Every item has a traceability ID (`A1`, `B2`, ...) and a profile tag:

- **`[BOTH]`** — applies to both artifacts.
- **`[DIAG]`** — diagnostics/test build only:
  `dist\diagnostics\CrimsonDesertAutoFishing.asi` +
  `dist\diagnostics\CrimsonDesertAutoFishing.ini` (logging + INI for the
  smoke test/bug reports; never shipped to consumers).
- **`[CONSUMER]`** — consumer release only:
  `dist\CrimsonDesertAutoFishing.asi` (single file, zero-config, zero-log,
  automatic activation, no INI/log).

**Release gates (in order):** (1) automated checks pass for both profiles
(**PASS at the 2026-12-28 20:41 UTC snapshot — see record below**); (2) issue #6 user
in-game smoke test passes on the `[DIAG]` build (**pending**); (3) final
`[CONSUMER]` artifact is **retested in game after the diagnostics pass**
(**pending**); (4) product/security sign-offs and resource budget recorded
(**pending**). Product policy source: `docs/product/CUSTOMER_REVIEW.md`.

**Import policy amendment (Option 1, 2026-12-28):** both profiles keep static
CRT `/MT` (no `/MD` redistributable DLLs; preserves single-file consumer
design). An empty `/MT` DLL imports `WriteFile`, `FlushFileBuffers`, and
`WriteConsoleW` for UCRT stdio init (verified with an empty `/MT` probe). The
consumer audit therefore allows that fixed CRT-inherent set **only** together
with proof of no mod-code write paths (B2–B4, D5); any other write/create/
delete API fails audit. Non-write CRT imports (e.g. seek-only
`SetFilePointerEx`) are permitted; they are not write/create/delete APIs.

**Current artifact & verification record (2026-12-28 20:41 UTC, reviewer re-verified):**

| Artifact | Size (B) | SHA-256 | Automated checks |
| --- | --- | --- | --- |
| `dist\CrimsonDesertAutoFishing.asi` (consumer) | 184,320 | `B94ACE93146EF642746BA8312DCBCAEC9D6289B847B1DE70D0F85F52103BE101` | `check_source` PASS (30); `verify_artifact --profile consumer` PASS (33); `check_consumer_runtime` PASS (7); `check_build_compat` PASS (24, 17/17) |
| `dist\diagnostics\CrimsonDesertAutoFishing.asi` | 217,088 | `EC317185FE379ACBDA6A6AEAAAD74CB80860197680337D256C4F42BFC39E1119` | `verify_artifact --profile diagnostics` PASS (34) |
| `dist\diagnostics\CrimsonDesertAutoFishing.ini` | 1,009 | `221D867724A5506B06BE2FB132DB723D4408A0B1781FA03E93FE4601C1633B0B` | template present next to diagnostics ASI |

These artifacts are **not release-ready**: gates (2)–(4) are pending user
in-game tests and sign-offs. Installed `bin64` still holds the older
pre-split diagnostics build (`E9914E39…`); see A9.

## A. Build and artifacts

- [ ] **A1 [BOTH]** `scripts/build-mod.bat` builds both profiles from a clean
      tree with only MSVC x64 + Windows SDK (no package manager/network):
      consumer `dist\CrimsonDesertAutoFishing.asi`; diagnostics
      `dist\diagnostics\CrimsonDesertAutoFishing.asi` +
      `dist\diagnostics\CrimsonDesertAutoFishing.ini`.
- [ ] **A2 [BOTH]** Build exits 0; `/W4` clean; MinHook sourced from
      `third_party/minhook` only.
- [ ] **A3 [BOTH]** Both ASIs are x64 (`Machine=0x8664`), PE32+ DLL, static
      CRT, no external MinHook DLL (`MinHook.dll` absent).
- [ ] **A4 [DIAG]** Diagnostics artifact built with `AF_DIAGNOSTICS=1` and its
      INI copied alongside it in `dist\diagnostics\`.
- [ ] **A5 [CONSUMER]** Consumer artifact built **without** `AF_DIAGNOSTICS`;
      no INI is shipped or copied into `dist\`/release package (only the ASI,
      plus optional LICENSE/README per release).
- [ ] **A6 [BOTH]** `tools/check_build_compat.py` passes against the target EXE
      (24 checks, 17/17 prologues) and mirrors `src/common.h` / `src/targets.cpp`.
- [ ] **A7 [BOTH]** `python tests/check_source.py` passes (profile-aware:
      diagnostics assertions for logging/INI; consumer assertions for no
      logger/config linkage and fixed 350/15000 constants) and
      `python tests/verify_artifact.py` passes on the final artifact(s),
      including consumer-specific audit checks.
- [ ] **A8 [BOTH]** Both final artifacts built from the same source snapshot
      (consumer without `AF_DIAGNOSTICS`; diagnostics with `AF_DIAGNOSTICS`)
      and audited (see record above); consumer artifact is not release-ready
      until gates (2)–(4) pass.
- [ ] **A9 [BOTH]** Smoke-test binary identity recorded: the build currently
      installed in `bin64` is the pre-split diagnostics artifact
      (`E9914E39…`); either record that hash if the user tests it as-is, or
      prefer installing `dist\diagnostics\` (`EC317185…` + INI) so the binary
      tested equals the audited diagnostics artifact. Hook logic is unchanged
      by the split (reviewed).

## B. PE exports / imports / strings

- [ ] **B1 [BOTH]** Only `InitializeASI` is exported (`dumpbin /exports` /
      `tests/verify_artifact.py`); no `MH_*`, no C++ mangled symbols, no
      helper exports.
- [ ] **B2 [BOTH]** Linked DLL allowlist is `KERNEL32.dll` (+ `bcrypt.dll` for
      SHA-256) only; no `ws2_32`, `wininet`, `winhttp`, `advapi32` registry
      APIs, or injection helpers. For the consumer `/MT` build the allowlist
      necessarily includes the pinned CRT-inherent imports `WriteFile`,
      `FlushFileBuffers`, `WriteConsoleW` (identical in an empty `/MT` probe);
      they are allowed only under the conditions in B3–B4.
- [ ] **B3 [CONSUMER]** Consumer zero-log/zero-config gate is proven by all of:
      (a) consumer link omits `config.cpp` and `logger.cpp` (no logger/config
      objects); (b) `AF_DIAGNOSTICS` undefined compiles logging/config out
      (no-op `LogWrite*` before formatting/locking); (c) artifact has no
      log/INI/config filename, config-key, or log strings (B4); (d) the version
      guard's only file open is read-only `CreateFileW(GENERIC_READ)` on the
      game EXE (+ `ReadFile`/`GetFileSizeEx`/`CloseHandle`, handle closed);
      (e) runtime no-file test (load consumer ASI, confirm zero files created,
      no log/INI path activity). Beyond the pinned CRT-inherent set
      (`WriteFile`, `FlushFileBuffers`, `WriteConsoleW`), **any** write/create/
      delete API import fails audit; the CRT-inherent imports are permissible
      only because no mod-code write path exists. Non-write CRT imports (e.g.
      seek-only `SetFilePointerEx`) are permitted. `/MT` is retained (not
      `/MD`).
- [ ] **B4 [CONSUMER]** Consumer artifact strings contain **no**
      `CrimsonDesertAutoFishing.log`, `CrimsonDesertAutoFishing.ini`,
      `[AutoFishing]`, `Enabled=`, `SkipStruggle`, `CatchDelayMs`,
      `WatchdogTimeoutMs`, `LogCatch`, `VerboseLog`, `LogInit`, `CONFIG:`,
      or logger/version-guard log text (`VERSION_GUARD`, `REFUSED`, `WATCHDOG`,
      `HOOK: installed`), and no URLs/registry/named-pipe/injection strings.
- [ ] **B5 [DIAG]** Diagnostics artifact retains explicit `WriteFile` /
      `FlushFileBuffers` logging imports and log/INI strings (expected; verify
      separately, `/MT` retained); still no URL/registry/network/injection
      strings.
- [ ] **B6 [BOTH]** No strings referencing URLs, HTTP, registry keys, named
      pipes, or cross-process injection APIs in either artifact.

## C. Version guard / fail-closed (retained in both profiles)

- [ ] **C1 [BOTH]** Supported EXE (SHA-256 `0B51531C…9FE1E`, size `326183832`,
      TimeDateStamp `0x6B2386B5`, SizeOfImage `0x13C1F000`) passes and installs
      hooks: diagnostics logs `VERSION_GUARD: PASS` + hook summary; consumer
      activates silently with no output/file.
- [ ] **C2 [BOTH]** Wrong EXE (renamed/different build or another
      `CrimsonDesert.exe`): zero hooks installed, game keeps running normally;
      diagnostics logs `REFUSED: executable profile mismatch`, consumer is
      silent (no file written).
- [ ] **C3 [BOTH]** Prologue mismatch (patched byte in scratch copy or
      compatible test hook): zero hooks installed (no partial set);
      diagnostics logs failing target/RVA, consumer is silent.
- [ ] **C4 [BOTH]** Main module absent (loader unit test): worker exits quietly
      without crashing; consumer writes nothing.
- [ ] **C5 [BOTH]** `MH_Initialize`/create/enable failure: disable + remove +
      uninitialize all created hooks; game untouched; diagnostics logs error,
      consumer silent.
- [ ] **C6 [BOTH]** `VerifyGameProfile` still checks fixed ImageBase, mapped PE
      headers, on-disk size + SHA-256, and all 17 executable-range 16-byte
      prologues **before** `InstallFishingHooks` (code inspection + C1–C3).

## D. Consumer zero-config / zero-log / no disk activity `[CONSUMER]`

- [ ] **D1** No config object/parser/clamping in consumer source or binary;
      no `Config`/`LoadOrCreateConfig`/`state::Configure` runtime dependency;
      fixed internal constants `CatchDelayMs = 350` and
      `WatchdogTimeoutMs = 15000` compiled in (single source; no INI/env/
      registry override).
- [ ] **D2** No logger object/translation unit linked; `LogWrite*` compile to
      no-ops before formatting, locking, or rate-limit bookkeeping; no log path
      constructed; `LogInit` never called.
- [ ] **D3** Automatic activation: launch the game with only
      `CrimsonDesertAutoFishing.asi` in `bin64` (no INI); mod is active without
      UI, hotkey, menu, toggle, or indicator; a caught fish is the only signal.
- [ ] **D4** Clean first launch and second launch create **no** log, **no** INI,
      and **no** other file in `bin64` or user dirs; before/after listing shows
      zero mod-caused changes to any file.
- [ ] **D5** No mod-created file handle remains open after init; Process
      Monitor (or equivalent) shows no write-mode `CreateFileW` / `WriteFile` /
      `FlushFileBuffers`/`WriteConsoleW` activity attributable to the mod (no
      log/INI path activity); only read-only `CrimsonDesert.exe` open/read/
      close for the version guard. CRT-inherent write imports (B2–B3) are
      allowed only with this runtime evidence of no mod-code calls.
- [ ] **D6** No persistent mod thread/timer after init; no steady-state mod
      handles; no per-frame disk I/O; 326 MB version-guard hash runs off the UI
      thread without a visible stall; memory delta documented.
- [ ] **D7** Disable = rename/remove the ASI; uninstall = delete the ASI; no
      registry entries, saved state, or mod-created files remain (leftover
      INI/log from older test builds may be deleted manually).

## E. Diagnostics/test config + logging `[DIAG]` (test-only)

- [ ] **E1** Missing `CrimsonDesertAutoFishing.ini` next to diagnostics ASI →
      created with defaults `Enabled=1`, `SkipStruggle=1`, `CatchDelayMs=350`,
      `WatchdogTimeoutMs=15000`, `LogCatch=1`, `VerboseLog=0`; log records
      `created_default`.
- [ ] **E2** Invalid values → default + WARN; out-of-range → clamp + WARN
      (`CatchDelayMs -5→0, 999999→5000`; `WatchdogTimeoutMs 10→1000,
      999999→120000`); unknown keys warn/ignore; `;`/`#` comments, CRLF/BOM,
      and >64 KiB input handled safely.
- [ ] **E3** `Enabled=0` or `SkipStruggle=0` → log inactive + no hooks
      installed (diagnostics-only test controls).
- [ ] **E4** Unreadable/ACL-denied INI → built-in defaults + WARN, no crash.
- [ ] **E5** Log is `CrimsonDesertAutoFishing.log` next to diagnostics ASI;
      append-only; timestamped `INFO`/`WARN`/`ERROR`/`DEBUG`; startup logs
      version, EXE path/hash result, config source, hook summary or refusal.
- [ ] **E6** Per-frame failures rate-limited (no flood); `LogCatch=0` gates
      catch lines only; `VerboseLog=0` gates `DEBUG` only; diagnostics log/INI
      are test artifacts and never shipped to consumers.

## F. State machine (both profiles)

- [ ] **F1 [BOTH]** Reset hooks wired for `HOOK_SET`, `GET_START`,
      `CONTROL_WAIT`, `CANCEL`, `CASTING`, `LURE_WAIT`, `DEFAULT`,
      `GET_START2`, `BIG_GET_START2`, `LURE_WAIT_NPC`, `CATCH_ING`
      (`stateFlag == 2`).
- [ ] **F2 [BOTH]** `CATCH_ING` arms only on the disarmed→armed transition when
      `stateFlag != 2`; repeated per-tick calls while armed never refresh
      `startMs` or clear `eventSent`; `stateFlag == 2` resets; unreadable flag
      never arms.
- [ ] **F3 [BOTH]** Natural `CHECK_SUCCESS` resets; `CANCEL` resets
      immediately; forced `CHECK_SUCCESS`/`GET_RESULT` remain armed until a
      reset hook or watchdog.
- [ ] **F4 [BOTH]** All state reads/writes atomic; `Arm` is CAS
      transition-only; elapsed math is unsigned and monotonic.
- [ ] **F5 [CONSUMER]** No runtime enable/disable/config gate in consumer:
      once the version guard passes, the mod arms on every `CATCH_ING`.

## G. Watchdog (both profiles)

- [ ] **G1 [BOTH]** Watchdog auto-disarms after fixed 15,000 ms
      (`kWatchdogTimeoutMs`) without a completed catch; diagnostics logs
      `WATCHDOG`, consumer is silent.
- [ ] **G2 [BOTH]** Watchdog runs only opportunistically in tick hooks
      (`PULL_CHECK`/`REEL_TICK_1`/`GET_RESULT`/`CHECK_SUCCESS`); no thread or
      timer.
- [ ] **G3 [BOTH]** Watchdog uses CAS episode disarm; next cast/`CATCH_ING`
      arms normally afterwards.
- [ ] **G4 [CONSUMER]** Watchdog timeout is not configurable/overridable in the
      consumer binary.

## H. Correct signatures and byte/field writes (both profiles)

- [ ] **H1 [BOTH]** `CHECK_SUCCESS` target is `0x14C1C00` (not `0x14C1C50`),
      prototype has **1 argument** returning `bool`/`uint8_t`; natural success
      is honored.
- [ ] **H2 [BOTH]** `PULL_CHECK` prototype takes the **4th argument as `float`
      in XMM3** (not `uint64_t`); trampoline preserves the call exactly.
- [ ] **H3 [BOTH]** `GET_RESULT` prototype has **2 arguments**; when forcing,
      returns `1` and writes cached byte `[*(p2+0x30)+0x90] = 1` with
      readable/writable validation before each dereference.
- [ ] **H4 [BOTH]** `REEL_TICK_1` overrides match verified fields:
      `p4+0x82 = 1`, `p4+0x84 = (dt > 0 ? 150*dt : 4.0f)`, fish ctx
      `+0xD0 = 150.0f`, `+0xD4 = 0.5f`; `dt` from `p3+0x24`, fish ctx from
      `p3+0x28`; writable-range checked before writes.
- [ ] **H5 [BOTH]** Every detour calls the original through the trampoline for
      all non-forced paths; no direct calls to patched RVAs; all detours
      `noexcept`.

## I. Event validation (both profiles)

- [ ] **I1 [BOTH]** Catch event globals `0x6ED980C`/`0x6ED9810` are read at use
      time (not cached at init), validated (`0 < id <= 0x225`); invalid → skip
      `INIT_EVENT`/`SEND_EVENT` (diagnostics warn, consumer silent); forced
      result still applies.
- [ ] **I2 [BOTH]** Descriptor uses `low = 0xFFFF`, `evtId` at desc+4, `evtVal`
      at desc+8 (matches game call sites); `SEND_EVENT(target, &senderSlot, buf,
      0)` with a stack slot holding `p3`, only after `INIT_EVENT`; event target
      `[*(p2+0x68)+0x58]` null-checked and readability-checked.
- [ ] **I3 [BOTH]** Single-flight event send (`TryBeginEventSend` + RAII
      release), at most once per arm cycle, only when armed and delay elapsed.

## J. Input vtable hook safety (both profiles)

- [ ] **J1 [BOTH]** Input manager resolved from `REEL_TICK_1` chain
      (`p3+0x18 → +0x20 → +0x28 → +0x20 → +0x10`); vtable slot `vtable[0x40/8]`
      read only after range validation.
- [ ] **J2 [BOTH]** Target validated inside `CrimsonDesert.exe` executable
      range; external-jump (`E9` destination outside image) rejected; in-image
      thunks allowed; self-detour recognized; `MH_CreateHook` only on a valid
      target.
- [ ] **J3 [BOTH]** Installed once; bounded retries (max 8 failures → give up,
      input forcing off); `MH_EnableHook` failure removes the created hook;
      failure leaves the game untouched (diagnostics logged, consumer silent).
- [ ] **J4 [BOTH]** While armed, returns `1` only for validated reel-press/
      reel-roll action IDs (`0x7011574`/`0x70114C8`; fallback hashes
      `0x04EAD8FC`/`0xD93D10D6` when globals are zero/sentinel/implausible,
      `< 0x10000`).
- [ ] **J5 [BOTH]** Otherwise passes through to the original; `actionId` `0` /
      `0xFFFFFFFF` never forced.

## K. Forbidden APIs and hygiene

- [ ] **K1 [BOTH]** No network, registry, process-open/inject, `LoadLibrary` of
      game internals.
- [ ] **K2 [BOTH]** No heavy work in `DllMain` (no file I/O, MinHook, SHA-256,
      logging); only `DisableThreadLibraryCalls` + worker thread creation.
- [ ] **K3 [BOTH]** `InitializeASI` exported and idempotent; only one worker
      ever runs (CAS).
- [ ] **K4 [BOTH]** No UI/hotkey/menu/indicator/overlay; no background
      polling; no timers.
- [ ] **K5 [CONSUMER]** No mod-code file-write paths and no config/logger code
      linked; only the pinned CRT-inherent `WriteFile`/`FlushFileBuffers`/
      `WriteConsoleW` imports allowed per B2–B3 (see B4/D1–D5).
- [ ] **K6 [BOTH]** No `third_party/` modifications; no new third-party code
      without notice.

## L. Non-modification of game, loader, and other mods

- [ ] **L1 [BOTH]** Hashes/mtimes of `CrimsonDesert.exe`, `winmm.dll` (UAL), and
      all other `bin64` files unchanged after launch.
- [ ] **L2 [CONSUMER]** `bin64` contains no mod-created files after launch
      (only the installed ASI; stale INI/log from older test builds may be
      removed by the user).
- [ ] **L3 [BOTH]** Coexistence: mod does not unload/disable other ASIs; never
      run consumer + diagnostics ASIs together or alongside other fishing mods.

## M. Manual in-game acceptance — diagnostics/test build `[DIAG]` (issue #6, pending user)

- [ ] **M1** Install `dist\diagnostics\` ASI + INI in `bin64`; launch; log shows
      profile verified + 15 hooks installed; main menu reached without crash.
- [ ] **M2** **Cast → bite → hook (manual):** reel minigame skipped within
      ~350 ms; fish caught; log shows event send and forced success;
      loot/reward granted normally.
- [ ] **M3** **Cancel:** cancel/escape during bite/catch → no forced success,
      state resets; immediate recast works.
- [ ] **M4** **Repeated catches:** 10+ consecutive catches without restart; no
      stuck state, no log flood, no crash.
- [ ] **M5** **Escape/recast:** cancel, change bait/rod, fast-travel/load save,
      fish again — works; stale armed state gone.
- [ ] **M6** Diagnostics controls: `Enabled=0` / `SkipStruggle=0` → log
      inactive, no hooks, fishing normal (test-only).
- [ ] **M7** **Alt-tab / loading:** alt-tab during catch, loading screen, or
      map/menu does not crash; watchdog disarms a stalled catch; next cast
      works.
- [ ] **M8** Combat, running, dialogue, quest/NPC fishing unaffected; no inputs
      stuck after catch.
- [ ] **M9** No Fishbane/Demi/Auto Fishing ASIs installed; record diagnostics
      artifact hash and log excerpt with the test report.

## N. Manual in-game acceptance — final consumer binary `[CONSUMER]`

Required **after** M passes, on the exact `[CONSUMER]` artifact intended for
release (retest, not inferred from the diagnostics build):

- [ ] **N1** Fresh install of only `CrimsonDesertAutoFishing.asi` (no INI/log)
      into `bin64`; launch reaches main menu without crash; before/after file
      listing shows no INI, no log, no new/modified files; no mod handle held.
- [ ] **N2** First catch (manual cast/bite/hook): minigame skipped within
      ~350 ms; fish caught; reward delivered — automatic activation with no
      config/UI.
- [ ] **N3** 5+ consecutive catches, then game restart and another catch — all
      work; still no files created.
- [ ] **N4** Cancel/escape/recast works; no stuck inputs or stale state.
- [ ] **N5** Wrong-build fail-closed: on a non-matching EXE (scratch copy/host
      harness, never patch the real EXE) the game behaves vanilla, no crash,
      zero hooks, no files written/logged.
- [ ] **N6** Uninstall: delete the ASI; next launch is vanilla; no leftover
      mod files, registry entries, or saved state.
- [ ] **N7** Resource check: no persistent mod thread after init; no
      steady-state mod handles; no measurable FPS impact; one-time 326 MB hash
      completes off the UI thread without visible stall; memory delta recorded.
- [ ] **N8** Artifact identity recorded: consumer ASI SHA-256, size, date,
      version `0.1.0`, built from the tagged source; audit outputs attached.
- [ ] **N9** Package/docs check (owner outside this folder): consumer package
      contains only the consumer ASI (+ LICENSE/README as chosen), no INI/log/
      diagnostics build; README/release notes state exact filename, loader
      prerequisite, supported build, manual cast/hook, no INI/log, disable/
      uninstall steps, fishing-mod conflict warning.
- [ ] **N10** Product sign-off recorded per `docs/product/CUSTOMER_REVIEW.md`
      §8 (customer-advocate gate).
