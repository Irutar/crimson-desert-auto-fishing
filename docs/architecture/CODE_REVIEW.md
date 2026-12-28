# Code Review — v0.1.0 final consumer-build architecture review

Snapshot: 2026-12-28 20:41 UTC (21:41 CET). Reviewed: final `src/*` (dual-profile split),
`scripts/build-mod.bat`, `tests/*`, `tools/check_build_compat.py`, artifacts
under `dist/`. Reviewer independently re-ran the static/runtime checks and
inspected the built binaries (dumpbin exports/imports, string scan, hashes).
Product decision source: `docs/product/CUSTOMER_REVIEW.md`; architecture
contract: `docs/architecture/ARCHITECTURE.md`; criteria:
`docs/architecture/ACCEPTANCE_CRITERIA.md`.

## Verdict

- **Consumer build (`dist\CrimsonDesertAutoFishing.asi`): READY FOR THE
  SMOKE-TEST / FINAL-RETEST STAGE — NOT release-ready.** Architecture, Option 1
  import policy, compile-time isolation, and all automated criteria pass at
  this snapshot. Release is gated on pending user in-game tests (issue #6
  diagnostics smoke test, then mandatory consumer retest), in-game zero-file/
  resource measurement, and product/docs sign-offs (G3–G7 below).
- **Diagnostics/test build (`dist\diagnostics\...`): ready to serve as the
  smoke-test artifact**; all automated checks PASS.

## Artifact identity (verified by reviewer)

| Artifact | Size (B) | SHA-256 (verified) |
| --- | --- | --- |
| `dist\CrimsonDesertAutoFishing.asi` (consumer) | 184,320 | `B94ACE93146EF642746BA8312DCBCAEC9D6289B847B1DE70D0F85F52103BE101` |
| `dist\diagnostics\CrimsonDesertAutoFishing.asi` | 217,088 | `EC317185FE379ACBDA6A6AEAAAD74CB80860197680337D256C4F42BFC39E1119` |
| `dist\diagnostics\CrimsonDesertAutoFishing.ini` | 1,009 | `221D867724A5506B06BE2FB132DB723D4408A0B1781FA03E93FE4601C1633B0B` |

- `dist/` contains exactly these three files (no consumer INI).
- Installed `bin64` test build is still the older **pre-split diagnostics**
  build (`E9914E39…`, 216,576 B); the consumer artifact is not installed. Hook
  logic is unchanged by the split (reviewed below), but record which binary
  the user smoke-tests or install `dist\diagnostics\` (`EC317185…` + INI).

## Dual-profile implementation review (confirmed in final source)

- **Build (`scripts/build-mod.bat`)**: two compile sets from one tree. Consumer
  = `hooks.cpp main.cpp state.cpp targets.cpp version_guard.cpp` (no
  `config.cpp`/`logger.cpp`, no `AF_DIAGNOSTICS`); diagnostics adds
  `config.cpp logger.cpp` + `/DAF_DIAGNOSTICS`. MinHook built once (`/MT`),
  linked into both. `/OPT:REF /OPT:ICF`; machine-agnostic MSVC discovery
  (PATH → `VCVARS64` → `vswhere` → common locations). Copies consumer ASI to
  `dist\`, diagnostics ASI+INI to `dist\diagnostics\`, and deletes stale
  `dist\CrimsonDesertAutoFishing.ini`.
- **Logger (`src/logger.h`)**: under `!AF_DIAGNOSTICS`, `LogInit`, `LogWrite`,
  `LogWriteRateLimited`, etc. are function-like no-op macros that discard the
  whole invocation and arguments before formatting/locking/bookkeeping; no
  logger TU/objects linked in consumer. Diagnostics keeps the real API.
- **State (`src/state.{h,cpp}`)**: fixed constants `kCatchDelayMsDefault = 350`
  and `kWatchdogTimeoutMsDefault = 15000`; `Configure`/`ShouldLogCatch`/
  `TryClaimCatchLog`/`TryClaimEventInvalidLog` are `AF_DIAGNOSTICS`-only.
  Consumer arm-once CAS, reset, watchdog CAS, `IsForceReady`, single-flight
  `TryBeginEventSend`/`EndEventSend`, `MarkEventSent` logic is identical
  (reviewed line-by-line; only logging claims gated).
- **Entry/bootstrap (`src/main.cpp`)**: consumer skips self-path/log/INI/config
  entirely; resolves EXE path only (`GetModuleFileNameW(nullptr)`), runs
  version guard, installs hooks, exits. `DllMain` (no `g_selfModule` in
  consumer) and `InitializeASI` converge on the same `EnsureWorkerStarted`
  CAS; one worker only. Diagnostics keeps log + INI + config gating.
- **Hooks (`src/hooks.cpp`)**: logging-only blocks gated with
  `AF_DIAGNOSTICS`; `AF_INPUT_HOOK_FAIL` avoids reason formatting in consumer
  (calls `RecordInputHookInstallFailure(nullptr)`) while preserving bounded
  retry/give-up state. Behavior parity confirmed for `CATCH_ING` arm/reset,
  `REEL_TICK_1` writable checks + overrides, `PULL_CHECK` `senderSlot = p3`
  with RAII single-flight send + readable target check, `CHECK_SUCCESS` /
  `GET_RESULT` forced paths with cached byte write, and
  `InstallFishingHooks` create-all/batch-enable/unwind. All detours `noexcept`.
- **Version guard (`src/version_guard.cpp`)**: consumer `Refuse()` is silent
  and `AF_REFUSE` drops detail formatting (`AF_DIAGNOSTICS` formats + logs);
  validation logic unchanged and fail-closed (fixed ImageBase, mapped PE
  headers, size + SHA-256, 17 executable-range 16-byte prologues before hooks).
  Only file open is `CreateFileW(path, GENERIC_READ, ...)` on the game EXE
  plus `GetFileSizeEx`/`ReadFile`/`CloseHandle`.
- **No behavioral/signature regressions** since the 20:55 review: H1, H2,
  M1–M6, L1, L3, L9 remain fixed (summary below).

## Option 1 import evidence (verified with dumpbin by reviewer)

- Consumer exports: only `InitializeASI`.
- Consumer linked DLLs: `bcrypt.dll`, `KERNEL32.dll` (no others).
- Pinned CRT-owned write-ish imports: `WriteFile`, `FlushFileBuffers`,
  `WriteConsoleW` (identical in an empty `/MT` probe; `/MT` retained — `/MD`
  rejected to keep single-file design).
- Read-only version-guard imports: `CreateFileW`, `ReadFile`, `GetFileSizeEx`,
  `CloseHandle`. Also present: `SetFilePointerEx` (seek-only, non-write CRT
  import; permitted).
- No other write/create/delete API imports.
- Diagnostics artifact separately verified (34 checks PASS): retains explicit
  `WriteFile`/`FlushFileBuffers` logging imports and log/INI strings.

## Consumer strings audit (reviewer scan)

- No `CrimsonDesertAutoFishing.log` / `.ini`, `[AutoFishing]`, `Enabled=`,
  `SkipStruggle`, `CatchDelayMs`, `WatchdogTimeoutMs`, `LogCatch`, `VerboseLog`,
  `LogInit`, `CONFIG:`, `VERSION_GUARD`, `REFUSED`, `WATCHDOG`, `HOOK: installed`
  strings; no URLs/registry/named-pipe/injection strings.
- Remaining application strings are cold-path version-guard error-format
  strings, hook target names, and the PE export-directory module name
  (`CrimsonDesertAutoFishing.asi`, expected) — see N1.

## Automated evidence (reviewer re-run on final artifacts)

- `python tests/check_source.py` → PASS (30 checks), exit 0.
- `python tests/verify_artifact.py --profile consumer` → PASS (33 checks),
  exit 0 (exports/imports/strings/17 prologues, consumer zero-log/config audit).
- `python tests/verify_artifact.py --profile diagnostics` → PASS (34 checks),
  exit 0 (logging/INI wiring + diagnostics INI template present).
- `python tests/check_consumer_runtime.py` → PASS (7 checks), exit 0
  (separate host process loaded consumer ASI, called `InitializeASI` twice,
  zero files created/modified next to ASI; scratch cleaned up).
- `python tools/check_build_compat.py` → PASS (24 checks, 17/17 prologues).
- `dumpbin` exports/imports: consumer only `InitializeASI`; imports
  `KERNEL32` + `bcrypt` with pinned CRT set as above.

## Residual risks / non-blocking notes

- **N1 (Low) — consumer cold-path strings:** `version_guard.cpp`'s
  `Format`/`error` branches still compile error-detail format strings
  (`"{name} @ RVA ... prologue mismatch..."`, `BCrypt... failed`, etc.) and
  `hooks.cpp` `kHookSpecs` retains target names; neither is a log/INI/config
  name/key/log-marker string and none are written or logged (silent
  `Refuse()`), so B4 passes. Optional hardening: gate `Format`/`error` detail
  strings under `AF_DIAGNOSTICS` as well (slightly smaller artifact).
- **N2 (Low) — worker allocation exceptions:** `VerifyGameProfile` uses
  `std::vector` (1 MiB buffer) / `std::string` formatting in the worker thread
  without a try/catch in `WorkerMain`; an OOM `bad_alloc` would terminate the
  game. Theoretical (pre-existing); wrapping the worker body in try/catch is
  cheap hardening.
- **N3 (Medium, measurement pending) — version-guard startup cost:** 326 MB
  SHA-256 + read happens off the UI thread (worker, after 200 ms Sleep) but
  in-game cost (time, CPU, no visible stall) is not yet measured; required by
  gate G6/CUSTOMER_REVIEW F10.
- **N4 (Process) — tested-binary identity:** installed `bin64` build is the
  pre-split diagnostics `E9914E39…`; new diagnostics `EC317185…` and consumer
  `B94ACE93…` have not been run in game. Smoke test can use the installed
  pre-split build if its hash is recorded (hook logic identical), but exact-
  artifact coverage prefers installing `dist\diagnostics\` first.
- **N5 (Low) — pre-existing concurrency windows:** R1 watchdog ABA window and
  R2 episode-untied in-flight event send remain unchanged (theoretical
  cross-thread reset/arm interleavings; single-threaded game dispatch).
- **N6 (Info) — host runtime check scope:** `check_consumer_runtime.py`
  exercises consumer startup + silent version-guard refusal (non-game host),
  proving no file activity; in-game zero-file/no-handle audit (acceptance D4/
  D5, N1/N7) is still required on the real EXE.
- **N7 (Info) — `SetFilePointerEx` import:** seek-only CRT import, not
  write/create/delete; permitted per amended B3.
- **N8 (Info) — `_beginthreadex` in `DllMain`:** CRT under loader lock
  (unchanged R3); UAL calls `InitializeASI` off-lock. Acceptable.

## Open release gates (do not claim release-ready)

- **G3 [Pending user]** Issue #6 in-game smoke test on diagnostics build
  (`ACCEPTANCE_CRITERIA.md` §M; install `dist\diagnostics\` or record installed
  `E9914E39…` hash).
- **G4 [Pending user]** Mandatory in-game retest of final consumer binary
  `B94ACE93…` (`ACCEPTANCE_CRITERIA.md` §N: launch, first catch, 5+ catches,
  cancel/escape/recast, restart, wrong-build fail-closed, uninstall).
- **G5 [Partial]** Host runtime no-file check PASS (7); in-game zero-file /
  no-handle / Process Monitor audit on the real EXE still required.
- **G6 [Pending]** Version-guard startup cost, memory delta, FPS, thread/
  handle budget measurements (CUSTOMER_REVIEW F10 / G6).
- **G7 [Partial]** README and AGENT_WORKFLOW consumer guidance resolved per
  customer-advocate §10 refresh; remaining: STATUS.md and TEST_PLAN.md sync by
  version-control, package audit (consumer archive contains only the consumer
  ASI + optional LICENSE/README), customer-advocate sign-off, security gate
  approval for Git writes.
- **G8 [Done — recorded]** Final consumer artifact hash/size recorded above
  (`B94ACE93…`, 184,320 B); include it in release notes/package when G3–G7
  close (never publish an untested rebuild).

## Prior review findings (status unchanged)

H1 (transition-only arm CAS), H2 (`senderSlot = p3`), M1 (p4 writable range),
M2 (`stateFlag == 2` reset/no-arm), M3 (forced paths stay armed until reset/
watchdog), M4 (consumer has no enable switch; diagnostics logs separated),
M5 (bounded input-hook retries, external-jump rejection, clean enable
failure), M6 (action-ID sentinel + fallback hashes), L1 (atomic `g_gameBase`),
L3 (single-flight event send RAII), L9 (event-target readability) — all remain
fixed in both profiles; no new blockers found in the final consumer split.

## Doc alignment (this pass)

- `ARCHITECTURE.md` §8/§12: current artifact hashes/sizes, verified split
  evidence, Option 1 import note, cold-path string note, open gates.
- `ACCEPTANCE_CRITERIA.md`: current artifact/verification record table, gate
  status (automated gate 1 PASS; user gates pending), A8/A9 tested-binary
  identity, `SetFilePointerEx` clarification in B3.
