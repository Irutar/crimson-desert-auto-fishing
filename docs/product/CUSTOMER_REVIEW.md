# Customer Review — Consumer Release UX & Resource Policy

| | |
| --- | --- |
| Reviewer | customer-advocate (product challenger) |
| Date | 2026-12-28 |
| Initial review snapshot | v0.1.0 test build / source tree; installed test ASI is 216,576 bytes; in-game smoke test had not been run at initial review |
| Post-implementation review | 2026-12-28 — consumer artifact `dist\CrimsonDesertAutoFishing.asi`, 184,320 bytes, SHA-256 `B94ACE93146EF642746BA8312DCBCAEC9D6289B847B1DE70D0F85F52103BE101`; see §10 |
| Verdict | **Consumer release: NOT APPROVED.** Post-implementation, the consumer build is **approved for user smoke test/retest only**; release remains blocked pending user tests, in-game zero-file/resource audit, release packaging, and final customer-advocate sign-off (see §10). |

## 1. Role charter

**Mission.** Represent the end customer. For every feature, option, file, and resource cost, ask: does the customer need it, what does it cost them, and what is the simplest honest UX?

**I review:** user-facing behavior; INI/config keys; logging and every disk write; RAM/CPU/file-handle costs; install/verify/disable/uninstall flow; README, test-plan, and release artifacts; and any in-game menu, indicator, or hotkey.

**I must be consulted before:**

- adding or keeping a customer-visible option, file, UI element, hotkey, or indicator;
- enabling any log file, config auto-create, disk write, background thread/timer, or heavier per-frame work;
- changing installation, activation, disabling, uninstallation, or packaged files;
- weakening safety features (version guard, watchdog);
- publishing consumer README/release notes or artifacts.

**Authority.** I may challenge and veto a consumer release until my findings are fixed or the user/orchestrator explicitly records a product decision accepting the risk. I do not own implementation or Git and make no code/config/build changes; this memo is my only write.

## 2. Executive decisions

1. **Consumer release is zero-config and zero-log:** one file, `CrimsonDesertAutoFishing.asi`, in `bin64`; no INI, no log file, no open log handle, no disk writes.
2. **Activation is fully automatic** through the ASI loader at game launch. There is no in-game menu, hotkey, toggle, or indicator. Verification is the catch itself. Reject adding an indicator/hotkey.
3. **Logging is test-only.** The pending smoke test should keep current logging. The consumer build must compile logging out of the shipped binary, not merely default a config flag to off.
4. **Remove all consumer config options:** `Enabled`, `SkipStruggle`, `CatchDelayMs`, `WatchdogTimeoutMs`, `LogCatch`, and `VerboseLog`. Keep 350 ms catch delay and 15 s watchdog as internal constants. Keep the watchdog and version guard.
5. **Remove INI auto-creation and stop shipping a consumer INI.** Every current key is redundant, developer tuning, or test-only.

## 3. Evidence from the current implementation

- `src/main.cpp`: the worker builds `moduleDir\CrimsonDesertAutoFishing.log` and calls `LogInit(logPath.c_str())` **before** `LoadOrCreateConfig(...)`. Every startup opens the log.
- `src/logger.cpp`: `CreateFileW(logPath, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr)` opens/creates the log, and the handle stays open for the process lifetime. Every line calls `WriteFile(...)` followed by **`FlushFileBuffers(g_logFile)`**.
- The log is append-only with no rotation or size cap. `OPEN_ALWAYS` + `FILE_APPEND_DATA` means it grows across every launch. Startup lines include `INIT: module=...`, config/log paths, and the EXE path/hash.
- There is **no true logging-off switch**. `LogCatch=0` only gates the `CATCH:` lines in `hooks.cpp`; `state::Arm` and `state::Reset` still emit `LogLevel::Info` lines unconditionally in `state.cpp`. `VerboseLog=0` only suppresses `LogLevel::Debug` in `logger.cpp`; Info/Warn/Error still write and flush.
- `src/config.cpp`: if the INI is missing, `CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr)` and `WriteFile(file, kDefaultIni, length, ...)` write a 726-byte default file on first launch. Editing it requires a game restart.
- `src/main.cpp`: `if (!config.enabled)` and `if (!config.skipStruggle)` both log that the mod is disabled and return before installing hooks. The two keys are behaviorally identical; `SkipStruggle` is the entire mod.
- `src/state.cpp`/`src/state.h`: the watchdog is opportunistic (called from existing hooks), uses atomics and CAS, and starts no thread or timer. It is a safety feature, not a user preference.
- `src/version_guard.cpp`: before hooks, it reads `CrimsonDesert.exe` with `GENERIC_READ` + `FILE_FLAG_SEQUENTIAL_SCAN`, hashes the 326,183,832-byte file with BCrypt SHA-256, verifies 17 prologues, and closes the handle. It performs no writes.
- There is no UI/hotkey/menu code. `DllMain`/`InitializeASI` starts one worker; the worker verifies the profile, installs hooks, logs `READY`, and exits. `state::Arm` is reached only when `CATCH_ING` follows a manual hook.
- `tests/check_source.py` currently hard-codes the old design: `REQUIRED_CONFIG_KEYS = ["Enabled", "SkipStruggle", "CatchDelayMs", "WatchdogTimeoutMs", "LogCatch", "VerboseLog"]`, requires both INI and log filenames, requires `LogInit`/`LogWrite`/`LogSetVerbose`/`ShouldLogCatch` wiring, and requires `state::Configure`. `tests/verify_artifact.py` checks exports/imports/prologues/URLs but does **not** audit disk writes or logging.
- `README.md` names the wrong files (`AutoFishing.asi`, `AutoFishing.ini`, `AutoFishing.log`), tells customers to copy an INI and inspect a log, and advertises a future "optional full auto-fishing" mode that is not implemented.

## 4. Decision review table

| Feature / option | Verdict | Customer rationale | Resource / disk / UX impact |
| --- | --- | --- | --- |
| Core: skip reel minigame after manual hook | **Keep for release** | This is the product promise. Without it there is no mod. Manual cast and hook must be stated clearly so "Auto-Fishing" is not mistaken for hands-free play. | Small in-process hook work only while fishing; no files or background thread. |
| Automatic activation on game launch | **Keep for release** | Lowest-friction UX: copy one ASI, launch, play. No in-game setup, menu, or toggle to forget. | Worker runs once after `Sleep(200)` and exits; no persistent thread. |
| Logging file/handle/line flushing | **Test-only** | Valuable for the pending smoke test and test-build diagnostics; not a customer feature. | Currently creates a file, holds a handle all session, calls `FlushFileBuffers` per line, logs install paths, and grows without bound. |
| INI auto-creation | **Remove** | A customer who installed one ASI should not get an unrequested config file written on first launch. Missing config should simply mean built-in defaults. | Eliminates `CREATE_NEW` + `WriteFile` disk write; avoids failure in protected/read-only folders and file clutter. |
| Shipped consumer INI / parser | **Remove** | No customer-facing setting survives this review. Zero-config is simpler to document, test, and support. | Eliminates config read/open and dozens of lines of README/acceptance/test explanation. |
| `Enabled` | **Remove** | To disable, close the game and rename/delete the ASI or use a mod manager. Editing an INI and restarting is more work and duplicates the same result. | Removes a config branch/docs item; no hot-reload benefit exists. |
| `SkipStruggle` | **Remove** | Setting it to `0` takes the exact same no-hooks path as `Enabled=0`; it is redundant and confusing. | Removes duplicate gating, docs, and test assertions. |
| `CatchDelayMs` | **Reduce** | 350 ms is internal timing tuned to the game's hook/catch animation, not a customer preference. Exposing unsafe tuning creates support risk. | Keep a compiled constant `350`; remove key, parser, clamps, range docs, and log warnings. |
| `WatchdogTimeoutMs` | **Reduce** | Customers do not need to choose a safety timeout; 15 s is a fail-safe, not a feature knob. | Keep internal `15000` constant; remove key/clamp/docs. |
| `LogCatch` | **Remove** | It does not turn logging off (ARM/RESET lines remain) and only helps test diagnosis. | Removes misleading control and `ShouldLogCatch` plumbing from the consumer path. |
| `VerboseLog` | **Remove** | Developer-only debug verbosity; it only gates `LogLevel::Debug`, not file I/O. | No consumer need. |
| Watchdog | **Keep for release** | Bounds stale armed state if a catch never completes, preventing stuck forced input. | No thread/timer; a few atomic checks in existing hooks. |
| Version guard | **Keep for release** | Fails closed after game patches instead of crashing or modifying a different binary; protects customers and reputation. | One 326 MB sequential read + SHA-256 at launch in the worker thread, then handle closed; no writes. Measure startup cost. |
| Consumer in-game indicator / hotkey / toggle | **Remove** (do not add) | Catch outcome is unambiguous feedback. A hotkey/menu adds input conflicts, UI/localization work, another failure path, and implies a feature toggle customers do not need. | Avoids extra input hook/UI code and support cases. |
| Optional full auto-fishing (README "Planned features") | **Remove** from v0.1.0 scope/docs | Not implemented. Mentioning it invites expectations of hands-free play and disappointment. Reintroduce only when built, validated, and separately reviewed. | Documentation-only now; avoids scope creep. |
| Consumer opt-in diagnostics | **Test-only** | Useful for support, but belongs in a separate diagnostics artifact, not the standard binary/config. See §5. | Standard build stays logging-free; diagnostics build is explicitly chosen for a bug report. |

## 5. Logging policy

### Test build (current, for pending smoke test)

- Keep current logging enabled for the pending in-game smoke test; the test plan depends on it. This build is **not** for customer distribution.
- Testers should not treat `LogCatch=0` as "logging off"; it only suppresses `CATCH:` lines.
- Treat the test log as potentially sensitive: it contains local install paths. Share it only in the bug report.

### Consumer build (release requirement)

**Hard rule:** the standard consumer build must not create a log file, open a log handle, write log bytes, or execute runtime logging work by default. Delete or leave stale `CrimsonDesertAutoFishing.log`/`.ini` out of release packages and README steps.

**Recommended mechanics:**

1. **Compile-time split.** Add a build mode, e.g. `AF_DIAGNOSTICS`: the test/diagnostics build compiles `logger.cpp`; the consumer build omits `logger.cpp` from the link and `logger.h` compiles `LogWrite`/`LogWriteRateLimited` to no-ops. `main.cpp` must not construct a log path or call `LogInit`.
2. **No runtime "off" shortcut.** Do not merely call `LogInit(nullptr)` in the consumer build: `LogWrite` still formats the message and takes `g_logMutex` before `WriteLineLocked` checks `g_logFile`. A no-op must happen before formatting, locking, and rate-limit bookkeeping.
3. **Remove all logging keys and logging decisions from the consumer path:** no `LogCatch`, `VerboseLog`, `ShouldLogCatch`, or log flag in `state::Configure`. Keep `state::Configure` only for internal constants if still needed, or fold constants into `state.cpp`.
4. **No INI, no auto-create.** With zero consumer config, there is no config file read or write to reason about. Built-in defaults are the contract.
5. **Verify in the artifact, not only in source:** build check that the consumer binary has no log filename/path string and no logger translation unit; review imports (`FlushFileBuffers` must be absent; `WriteFile` should be absent once logger and INI auto-create are gone); run a clean first-launch and second-launch under Process Monitor or a before/after file listing and confirm **zero** mod-created/modified files and no open log handle.

**Opt-in diagnostics judgement.** A customer config switch in the standard binary is a small footgun: users copy old INIs/forums settings, forget they enabled it, and logs grow silently. For v0.1.0 the support value is better served by a **separate, clearly labeled diagnostics build** (the test build or a cleaned diagnostic variant) supplied only when a bug report needs it. Do not tell users to put both ASIs in `bin64` at once—they hook the same functions. The standard release asset contains only the consumer ASI.

If the orchestrator insists on single-artifact opt-in later, it must be a single optional, manually created INI key `Diagnostics=0` (absent = off), parsed **before** any logger initialization; only an exact `1` opens the log. It must never auto-create the INI, never ship with `Diagnostics=1`, cap the log (e.g. 1 MiB), avoid per-line `FlushFileBuffers`, and document how to turn it off. That is not recommended for v0.1.0.

## 6. Activation UX

**Answer: activation is automatic; no in-game activation action is required.** Under the current architecture the ASI loader loads the mod at game launch, the worker verifies the game profile, installs hooks, and exits. After that, the mod arms only when the player manually hooks a fish (`CATCH_ING`); cast and hook remain manual. There is no menu, hotkey, overlay, or indicator.

### Customer steps

**Install (one file):**

1. Close Crimson Desert and back up saves. Confirm the game is exactly build **2.07.03 / EXE `1.0.0.4090`**.
2. Confirm an ASI loader is present in `...\Crimson Desert\bin64` (for example Ultimate ASI Loader's `winmm.dll`; this project does not ship or install a loader). Remove/disable other fishing ASIs.
3. Copy only `CrimsonDesertAutoFishing.asi` into `bin64`. No INI is needed or created.
4. Launch the game.

**Verify active (no log needed):**

- Cast manually, wait for the bite, and manually hook the fish. The reel/struggle minigame should be skipped after about 350 ms and the fish should be caught and delivered to inventory. That result is the activation signal.
- If the normal minigame runs on the supported game build, the mod is inactive: check the ASI loader, remove conflicting fishing mods, and confirm the EXE version/build. There is no in-game status display; fail-closed vanilla behavior is intentional.

**Disable:** close the game, then rename the ASI (for example `.asi.off`), remove it, or toggle it off in a mod manager if one is used. There is no in-game toggle.

**Uninstall:** delete `CrimsonDesertAutoFishing.asi`; delete any leftover `CrimsonDesertAutoFishing.ini`/`.log` from older/test builds if present. No registry entries, network access, or saved state are created by this design.

**Explicitly rejected:** an in-game indicator, notification toast, menu entry, or enable/disable hotkey. They add hook/input/UI/localization failure modes for no customer benefit; the caught fish is sufficient feedback. Also state at the top of the consumer README that this is **not hands-free auto-fishing**: the player still casts and hooks manually.

The current README claim that "the usual `winmm.dll` ASI loader is already present" is not universally true; make loader presence a clear prerequisite rather than an assumption.

## 7. Recommended consumer configuration

```text
No CrimsonDesertAutoFishing.ini is shipped, required, or auto-created.

Built-in behavior:
  Skip reel/struggle after manual hook = on
  Catch settle delay                    = 350 ms (internal constant)
  Watchdog timeout                      = 15,000 ms (internal constant)
  Logging / diagnostics                 = off (not compiled into the consumer build)
```

If a consumer kill switch is later proven necessary, the only acceptable fallback is one optional, manually created, read-only `Enabled=0` override; never auto-create it and do not retain the other keys. It is not recommended for v0.1.0 because rename/remove/mod-manager toggle already covers the need.

## 8. Release gate checklist

- [ ] Pending user in-game smoke test passes on 2.07.03 / 1.0.0.4090.
- [ ] Logging is compiled out of the exact consumer artifact: no logger code, no log filename/path string, no `LogInit`, no `LogCatch`/`VerboseLog` keys.
- [ ] Disk-write audit passes: clean first launch and a second launch create **no** log/INI/new file, hold **no** log handle, and modify **zero** bytes in `bin64`; no mod-code write path (pinned MSVC `/MT` UCRT startup imports `WriteFile`/`FlushFileBuffers`/`WriteConsoleW` are acceptable only with source/runtime proof they are never called by mod code — see §10); confirm with Process Monitor or before/after file listing.
- [ ] Resource budget measured and recorded: no persistent mod thread after initialization, no steady-state handles, no per-frame disk I/O, no measurable gameplay FPS impact, and the one-time 326 MB version-guard read/SHA-256 completes off the UI thread without a visible stall. Memory delta is documented.
- [ ] Consumer package contains only the intended consumer ASI (plus license/readme as chosen); no test INI, log, or diagnostics build in the standard download.
- [ ] Consumer README/release notes are accurate: exact `CrimsonDesertAutoFishing.asi` filename; one-file install; ASI-loader prerequisite; exact supported build; **manual cast/hook** stated plainly; no INI/log instructions; disable/uninstall steps; fishing-mod conflict warning; stale "no binary release" and "planned full auto-fishing" claims removed.
- [ ] Tests and docs are aligned with the consumer profile: `tests\check_source.py` no longer demands old keys/log wiring (or runs test-profile assertions separately); `tests\verify_artifact.py` passes; `docs\testing\TEST_PLAN.md` and `docs\architecture\ACCEPTANCE_CRITERIA.md` distinguish test build from consumer build.
- [ ] Final consumer binary is retested, not just the test build: launch, first catch, 5+ consecutive catches, cancel/escape/recast, game restart, wrong-build fail-closed, uninstall. Record artifact version/hash.
- [ ] No in-game indicator/hotkey, no background polling, no registry/network, no extra APIs; customer-advocate sign-off recorded.

## 9. Findings for orchestrator / implementation

- **F1 [Blocker] — Consumer logging is unconditional and synchronous.** `LogInit` runs before config loading; `logger.cpp` uses `FILE_APPEND_DATA`/`OPEN_ALWAYS` and calls `FlushFileBuffers` after every line. Build the consumer ASI with logging compiled out and no log path/handle. Do not rely on an off switch.
- **F2 [Blocker] — No current setting actually disables logging.** `LogCatch=0` still emits unconditional `ARM`/`RESET` Info logs; `VerboseLog=0` only suppresses Debug; the handle opens before config is read. Do not document either key as "logging off."
- **F3 [Blocker] — Tests and acceptance docs encode test-only behavior.** `tests\check_source.py` requires all six config keys, INI/log names, and logging/configure wiring; `ACCEPTANCE_CRITERIA.md` D/J and `TEST_PLAN.md` require INI creation and log inspection. Split test-profile versus consumer-profile checks; `verify_artifact.py` does not cover disk writes, so add the release audit.
- **F4 [Blocker] — README is wrong for customers.** It names `AutoFishing.asi/.ini/.log` while the artifacts are `CrimsonDesertAutoFishing.*`; it instructs copying an INI and reading a log; it advertises unimplemented full auto-fishing. Rewrite for one-file consumer install before release.
- **F5 [Blocker] — Final consumer binary is untested.** The only smoke test is still pending and applies to the test build. After logging/config are removed, retest the consumer build itself. No consumer release before both pass.
- **F6 [High] — Remove INI auto-create and consumer INI.** `config.cpp` creates a 726-byte file via `GENERIC_WRITE` + `CREATE_NEW` + `WriteFile` on first launch. A zero-config mod should neither require nor write it.
- **F7 [High] — Reduce config to internal constants.** `Enabled` and `SkipStruggle` are duplicate no-hook gates; `CatchDelayMs` (350 ms) and `WatchdogTimeoutMs` (15 s) are safety/tuning constants, not customer choices; `LogCatch`/`VerboseLog` are test-only. Keep the watchdog and version guard unchanged in behavior.
- **F8 [High] — Clean the release artifact and build path.** `scripts\build-mod.bat` copies `config\CrimsonDesertAutoFishing.ini` into `dist` and links `logger.cpp`. Add a consumer release profile that omits config/logger from the link and package, and check imports/strings plus runtime file activity.
- **F9 [High] — Fix activation documentation and reject indicator/hotkey.** Activation is automatic after loader load; verify via a manually hooked fish. Replace the "usual `winmm.dll` is already present" assumption with a prerequisite. Do not add in-game status UI/input bindings.
- **F10 [Medium] — Keep the version guard, but measure and document its cost.** It reads/hashes the full 326 MB EXE once per launch and fails closed to vanilla on a game patch. That is the right customer behavior; record the startup cost in the resource budget and explain the silent no-op after updates.
- **F11 [Medium] — Current test log is unbounded and path-revealing.** Append-only with no rotation and install paths in startup lines. Acceptable for the pending smoke test only; do not ship it. If a diagnostics build is offered, cap log size, avoid per-line flushes, and make the opt-in explicit.

## 10. Post-implementation review — 2026-12-28

**Verdict: APPROVED for user smoke test / consumer retest only. NOT APPROVED for consumer release.** The original consumer-build findings are resolved or scoped; final release sign-off is withheld only for genuinely open gates: pending user tests, in-game zero-file/resource measurements, consumer-only packaging, and final sign-off on the exact tested artifact.

### Verified evidence (read-only review)

- **Artifact identity confirmed:** `dist\CrimsonDesertAutoFishing.asi` is **184,320 bytes**, SHA-256 `B94ACE93146EF642746BA8312DCBCAEC9D6289B847B1DE70D0F85F52103BE101`. `dist` root has no `.ini`/`.log`; the separate diagnostics build lives under `dist\diagnostics\` (217,088-byte ASI + 1,009-byte INI, SHA-256 `EC31…1119` / `221D…330B`).
- **Automated checks independently re-run:** `tests\check_source.py` **PASS (30)**; `tests\verify_artifact.py` consumer **PASS (33)**; `tests\verify_artifact.py --profile diagnostics` **PASS (34)**. Diagnostics verification requires `--profile diagnostics`; the default target/profile is consumer.
- **Consumer artifact audit:** only export `InitializeASI`; imports only `kernel32.dll` + `bcrypt.dll`; no log/INI filenames, no config keys, no `LogInit`/`LogWrite`, and no log marker strings (`CONFIG:`, `INIT:`, `READY:`, `ARM:`, `RESET:`, `WATCHDOG:`, `REFUSED:`, `VERSION_GUARD`). The only write-ish imports are the pinned CRT-inherent set (`WriteFile`, `FlushFileBuffers`, `WriteConsoleW`) allowed under the Option 1 amendment; version-guard read imports (`CreateFileW`, `ReadFile`, `GetFileSizeEx`, `CloseHandle`) are present and no other write/create/delete API is imported.
- **Source split verified:** consumer compiles without `AF_DIAGNOSTICS`; `config.cpp` and `logger.cpp` are omitted from the consumer link; `logger.h` defines argument-dropping no-op macros; consumer `main.cpp` builds no log/INI paths and never calls `LogInit`/`LoadOrCreateConfig`; `state.h` holds fixed constants `kCatchDelayMsDefault = 350` and `kWatchdogTimeoutMsDefault = 15000`; watchdog and version guard are unchanged; no UI/hotkey/indicator code exists.
- **Runtime evidence inspected:** the reported `tests\check_consumer_runtime.py` PASS runs the ASI in a separate Python host and versions-guard refuses harmlessly because the host is not the game EXE. It validates zero files created/modified on that path, but it is **not** a substitute for the in-game clean first/second launch audit with hooks active.
- **Docs rechecked after tester/version-control sync:** `README.md`, `docs/AGENT_WORKFLOW.md`, `docs/STATUS.md`, `docs\testing\TEST_PLAN.md`, `docs\architecture\CODE_REVIEW.md`, and `docs\architecture\ACCEPTANCE_CRITERIA.md` now agree on the dual-profile design, final artifact hashes, Option 1 CRT-inherent imports, consumer-only packaging, and pending user gates; no customer-facing documentation blocker found.

### F1–F11 status

| Finding | Status | Evidence / residual condition |
| --- | --- | --- |
| F1 Consumer logging unconditional | **Resolved for consumer** | Logging/config compiled out; no logger/config TUs linked; no log path/handle/write code; diagnostics-only logging retained. |
| F2 No true logging-off switch | **Resolved for consumer** | No logging/config keys in consumer; `LogCatch`/`VerboseLog` remain diagnostics-test-only. |
| F3 Tests/docs encode old behavior | **Resolved** | Tests and docs are synced: `TEST_PLAN.md` documents the pinned CRT-inherent imports, uses `--profile diagnostics`, and records final hashes/sizes; `STATUS.md`, `README.md`, `AGENT_WORKFLOW.md`, and architecture docs reflect the post-implementation state. |
| F4 README wrong for customers | **Resolved** | README has manual cast/hook warning, exact `CrimsonDesertAutoFishing.asi` one-file install, loader prerequisite, automatic activation, no menu/hotkey/indicator, no INI/log/disk writes, disable/uninstall, diagnostics separate, no unimplemented auto-cast. |
| F5 Final consumer binary untested | **Open — release blocker** | Consumer ASI is not installed or tested in-game. Retest N1–N9 on exact artifact after the pending diagnostics smoke test passes. |
| F6 INI auto-create / consumer INI | **Resolved** | No INI at `dist` root; build script copies INI only to `dist\diagnostics`; consumer has no `LoadOrCreateConfig`/config keys/auto-create path. |
| F7 Reduce config to constants | **Resolved** | Consumer uses fixed 350/15000 constants, no `state::Configure`; watchdog and version guard retained. |
| F8 Clean artifact/build path | **Resolved; packaging condition** | Dual-profile build script verified; consumer build excludes config/logger and ships only the ASI. `dist\diagnostics\` remains in the repo tree; never zip `dist` wholesale — the release archive must contain only the consumer ASI (+ LICENSE/README as chosen). |
| F9 Activation UX / reject indicator | **Resolved** | README states automatic loader activation, manual cast/hook, verify-by-catch, disable/uninstall; no UI/hotkey/indicator; AGENT_WORKFLOW consumer gate added. |
| F10 Version guard cost measured/documented | **Open — in-game measurement gate** | Read-only version guard retained; no recorded in-game measurement yet of 326 MB hash timing/no visible stall, steady-state thread/handles, memory delta, or FPS impact. Measure during consumer retest (G6/D6/N7) before final release. |
| F11 Test log unbounded/path-revealing | **Scoped, non-blocking for consumer** | Diagnostics log/INI remain test/support-only; README states the diagnostics build is a separate support download and never included in the consumer download. Consumer has no log code, INI, config keys, or file writes. |

### README / AGENT_WORKFLOW / STATUS / packaging check

- **`README.md`:** no customer-facing blocker. It states the build is prepared/verified but not release-ready, warns that cast/hook remain manual, documents one-file install, loader prerequisite, automatic activation, no INI/log/disk writes, disable/uninstall, duplicate-fishing-mod conflict, and that diagnostics is a separate support download never included in the consumer download.
- **`docs/AGENT_WORKFLOW.md`:** no customer-facing blocker; customer-advocate role and consumer release gate are included and consistent with this review.
- **`docs/STATUS.md`:** no customer-facing blocker; post-implementation state, exact artifact hashes, customer-advocate verdict, and remaining release gates G3–G8 are current.
- **`docs/testing/TEST_PLAN.md`:** synced; pinned CRT-inherent imports documented, diagnostics verify command uses `--profile diagnostics`, final hashes/sizes recorded, Profile B status is pending user retest.
- **`docs/architecture/CODE_REVIEW.md`:** synced; final verdict is READY FOR SMOKE-TEST / FINAL-RETEST STAGE — NOT release-ready, with final hashes and open gates G3–G8.
- **Packaging:** build output is correct (consumer ASI at `dist\` root; diagnostics files under `dist\diagnostics\`), but the consumer release archive has not yet been produced. At release time include only `dist\CrimsonDesertAutoFishing.asi` (+ LICENSE/README as chosen), never `dist\diagnostics\`, INI, or logs. If the artifact is rebuilt, its SHA-256 changes — re-run audits and retest the exact new artifact.

### Conditions for final consumer-release sign-off (only genuinely open items)

1. User completes the pending **in-game smoke test (issue #6)** on the installed pre-split test build (`E9914E39…`) or the audited diagnostics build, and reports pass; do not replace the installed test build before the test.
2. Install only the consumer ASI (`B94ACE…E101`) into a clean `bin64` (no `.ini`/`.log`, no diagnostics build, no other fishing mod) and pass consumer retest **N1–N9**: launch/automatic activation, first catch, 5+ consecutive catches, cancel/recast, restart, wrong-build fail-closed, uninstall, and in-game zero-file-activity/no-handle checks on first and second launch.
3. Record the in-game resource budget (G6/D6/N7): one-time 326 MB version-guard hash timing/no visible stall off the UI thread, memory delta, no persistent mod thread/steady handles, and no measurable FPS impact.
4. Produce the consumer-only release archive (G8) and verify it contains only `CrimsonDesertAutoFishing.asi` (+ LICENSE/README as chosen), with no `dist\diagnostics\`, INI, or logs.
5. Final **customer-advocate sign-off** on the exact tested artifact + README/package; any subsequent code/docs/product change requires fresh review per §1. No new logging, config options, hotkey, or indicator may enter the consumer build.
6. Optional cleanup (not a release artifact blocker): update the stale GitHub issue #3 text via the approved `request-text` flow; Git/security-gate approvals remain outside customer-advocate scope.
