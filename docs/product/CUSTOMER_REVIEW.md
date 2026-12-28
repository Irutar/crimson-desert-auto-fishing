# Customer Review — Consumer Release UX & Resource Policy

| | |
| --- | --- |
| Reviewer | customer-advocate (product challenger) |
| Date | 2026-12-28 |
| Initial review snapshot | v0.1.0 test build / source tree; installed test ASI is 216,576 bytes; in-game smoke test had not been run at initial review |
| Post-implementation review | 2026-12-28 — consumer artifact `dist\CrimsonDesertAutoFishing.asi`, 184,320 bytes, SHA-256 `B94ACE93146EF642746BA8312DCBCAEC9D6289B847B1DE70D0F85F52103BE101`; see §10 |
| Final pre-release review (v2.07.03) | 2026-12-28 — consumer ASI `73B3323D…A437894` (184,320 B), release ZIP `59778A17…A5A8` (102,384 B), Nexus artwork reviewed; see §11 |
| Historical pre-publish snapshot (superseded) | 2026-12-28 — consumer ASI `349D8BFC…0D2E` (184,832 B), DMM ZIP `62B5AADE…5EE2` (98,100 B), intermediate manual ZIP `1F5E20D1…72B4` (103,717 B), diagnostics `A8689BBF…` reset-liveness PASS; see §12 history |
| Verdict | **Consumer release: FINAL SIGN-OFF — APPROVED FOR PUBLICATION (current controlling verdict).** G4 consumer retest passed on `349D8BFC…` (catches work; zero-file activity confirmed); release wording, AI disclosure, DMM/manual archive contents, and rebuilt manual ZIP **104,055 B `B3CF1E63…D6AD`** are verified; all earlier stage must-fixes resolved. Publication remains subject to security-gate approval and the user's GitHub release/Nexus upload of the exact verified snapshot. All earlier verdicts (§10–§12 stage notes) are historical and superseded by the §12 FINAL SIGN-OFF. |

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

## 10. Post-implementation review — 2026-12-28 (historical — superseded)

> **Historical record only — superseded by §11 and the §12 FINAL SIGN-OFF; not current release state.**

**Historical verdict (not current state; superseded by §11 and the §12 FINAL SIGN-OFF): APPROVED for user smoke test / consumer retest only. NOT APPROVED for consumer release at that stage.** The original consumer-build findings are resolved or scoped; final release sign-off is withheld only for genuinely open gates: pending user tests, in-game zero-file/resource measurements, consumer-only packaging, and final sign-off on the exact tested artifact.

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

## 11. Pre-release review — v2.07.03 + artwork — 2026-12-28 (historical — superseded)

> **Historical record only — superseded by the §12 FINAL SIGN-OFF; not current release state.**

**Historical verdict (not current state; superseded by the §12 FINAL SIGN-OFF): APPROVED FOR CONSUMER RETEST; CONDITIONAL RELEASE APPROVAL at that stage.** The v2.07.03 consumer build, release docs, package layout, and artwork were customer-ready in substance. Publication remains gated on the user's quick consumer retest on the exact installed ASI, the in-game zero-file/resource budget, final status/docs refresh, rebuilding the ZIP after release-status text is final, and final hash/package sign-off.

### Artwork verdict: APPROVED — no must-fix

- Viewed both actual PNGs: banner **1280×720** RGB and icon **512×512** RGB. Original vector/clay-diorama fishing illustration; no game art, official logos, or misleading third-party assets.
- Banner hierarchy is clear at full size and thumbnail: title, “Hook the fish. Skip the minigame.”, “REEL MINIGAME SKIPPED / You still cast & hook — caught in ~350 ms”, version `v2.07.03 · Game build 2.07.03`, feature chips, and the “Fan-made · Not affiliated with Pearl Abyss” disclaimer. Icon is legible with dominant “AUTO-FISHING” title and “YOU HOOK · SKIP THE REEL · ~350 ms”; warm clay palette contrasts well with the teal water.
- No misleading hands-free claim; manual cast+hook is explicit. **Optional copy polish (non-blocking):** say “caught ~350 ms after hook” instead of “caught in ~350 ms” to remove any timing ambiguity.
- Editable HTML/SVG sources live under `dist\nexus\`; artwork is confirmed absent from the consumer ZIP.

### Docs / package / artifact review

- `README.md`, `CHANGELOG.md`, and `docs/releases/2.07.03.md` are consistent: mod version **2.07.03** mirrors game build **2.07.03** / `CrimsonDesert.exe` **1.0.0.4090**; manual cast+hook is prominent; consumer is one-file, zero-config, zero-log, auto-activating with no in-game UI; loader prerequisite, fail-closed version guard, disable/uninstall, conflict warning, and separate diagnostics build are accurate; no unimplemented auto-cast/auto-hook is advertised. Nexus BBCode copy is clear and accurate; the manual-first Nexus publishing note matches API/ToS reality (no browser automation).
- Artifact hashes match: consumer ASI **184,320 B / `73B3323DC71C4D3E2037B9F9EDAB68573F1A2F1219A8EDFE80A53BAE0A437894`**; diagnostics ASI/INI match release notes (`8C6C4B6A…FB91` / `A7F17575…14E0`); `src\common.h kModVersion` is `2.07.03`. G3 smoke test PASS is recorded on pre-bump diagnostics `E991…`; consumer retest is pending.
- Release ZIP verified: **102,384 B / SHA-256 `59778A17B2A6CB793B3890C162A925BC3E2815A09DC9BF2966060AF8A8E0A5A8`**, exactly five flat entries — `CrimsonDesertAutoFishing.asi`, `README.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `CHANGELOG.md`. Embedded ASI hash matches `73B3323D…`; every doc entry matches the repo root; no diagnostics, INI, logs, Nexus/artwork, scripts, or source; `.sha256` and manifest agree.

### Must-fix before publication at that stage (historical — resolved/superseded by final sign-off)

1. **The current ZIP embeds a pre-release README.** The packaged `README.md` states “Not yet release-ready”, “awaiting the user's quick consumer retest”, and “No public release exists yet”. After the consumer retest passes and the resource budget is recorded, update the README status, release-notes page status line, and STATUS to final release-ready wording; rebuild the ZIP with `scripts\package-release.ps1`; record the new ZIP size/hash/manifest; and obtain final customer-advocate package sign-off. **Do not publish the current `59778…` ZIP as the final release.** If the consumer ASI remains unchanged (`73B…`), the binary retest remains valid; any rebuild of the ASI requires fresh audits and retest.
2. **Close the remaining release gates:** G4 consumer retest on the exact installed consumer ASI (`73B3323D…`): launch/automatic activation, first catch, 5+ consecutive catches, cancel/recast, restart, wrong-build fail-closed, uninstall, and in-game zero-file/no-handle checks on first and second launch; G5/G6 in-game zero-file/no-handle and resource budget measurements (326 MB version-guard hash timing/no visible stall, memory delta, no persistent thread/steady handles, no measurable FPS impact); G7 security-gate approvals; final docs/STATUS sync; final customer-advocate sign-off on the rebuilt package.

### Nice-to-have (non-blocking)

- The packaged README links to `docs/STATUS.md`, `docs/releases/2.07.03.md`, etc., which are not inside the ZIP; for release, point those links at repository URLs or omit repo-only links from the packaged README.
- Optional artwork wording “after hook” and optional stale GitHub issue #3 text cleanup (9→15 hooks, via approved `request-text`).

## 12. Pre-publish review and FINAL SIGN-OFF — 2.07.03 reset-liveness candidate — 2026-12-28

**Stage verdict (historical — superseded by FINAL SIGN-OFF below): CONDITIONAL APPROVAL** to proceed with the stage must-fixes, rebuild the archives, and request the security gate; not cleared for public upload until G4/G5/G6 passed and the rebuilt package was signed off.

### Verified good (no blocker)

- **Artifact integrity:** consumer ASI **184,832 B `349D8BFC9C45C34EC1DC5858C370AE3193B98B847633B1D7613BAD618A300D2E`** is embedded byte-for-byte in both archives (hash match). DMM ZIP **98,100 B `62B5AADE…5EE2`** has exactly 3 flat entries — ASI at root, `CrimsonDesertAutoFishing-LICENSE.txt`, `CrimsonDesertAutoFishing-THIRD_PARTY_NOTICES.txt` — with no manifest/modinfo/INI/log/diagnostics. Manual ZIP **103,717 B `1F5E20D1…72B4`** has exactly 5 flat entries — ASI, `README.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `CHANGELOG.md` — and no artwork/scripts/source; sidecars match; packaged README equals repo README.
- **Claims/install:** manual cast+hook, zero-config/zero-log (no INI/log/handle/disk writes; diagnostics separate and absent), 2.07.03 / EXE 1.0.0.4090 fail-closed only, loader prerequisite, disable/uninstall, and other-fishing-ASI conflict are accurately and prominently stated. DMM steps (DMM mod 633, deploy `-DMM.zip`, ASI loader prerequisite, uninstall) match the researched DMM ASI add-on spec; prefixed docs suit DMM's flat library. Reset-liveness is supported by the diagnostics in-game PASS (3 catches in one session, RESET ignored, GET_RESULT forced 1 at 359 ms).
- **Nexus checklist:** manual-first workflow is correct and actionable — summary/BBCode, AI categories, permissions, MinHook credit, images, DMM main + manual file, DMM requirement, publish, credentials never shared.

### Must-fix at this stage (historical — both resolved; see FINAL SIGN-OFF below)

1. **Packaged README says pre-release/unpublished (resolved).** `README.md:9-15` (“final candidate … awaiting the user's quick final retest … No public release exists yet”) and `README.md:35` (“not yet published”) are copied verbatim into `dist\release\CrimsonDesertAutoFishing-2.07.03.zip` (`README.md`). After G4/G6 pass, replace with release-ready/published wording; also flip `docs/releases/2.07.03.md:10` status row and `docs/STATUS.md:8` (and matching gate text) to release-ready; rebuild the manual ZIP via `scripts\package-release.ps1`, update ZIP hash/sidecar/manifest and release-notes/STATUS checksums. **Do not publish that intermediate `1F5E20D1…` manual ZIP (historical — superseded by the verified final `B3CF1E63…` ZIP below).** DMM ZIP embeds no README; if the ASI stays `349D8BFC…`, the binary retest remains valid; any ASI rebuild requires fresh audits/retest.
2. **AI disclosure wording is inconsistent and mislabels human oversight (resolved).** `README.md:193-200`, `CHANGELOG.md:60`, and `docs/releases/2.07.03.md:145-154` say “AI assistance” without stating majority AI generation, while `docs/releases/2.07.03.md:246` correctly says AI agents produced the majority. Reword all three to state plainly: the majority of C++ source, tests, build scripts, and documentation was generated by AI agents (GitHub Copilot agentic workflow in VS Code, Copilot Agent Host; session models DeepSeek V4 Flash / `deepseek-flash` family); banner/icon artwork was AI-generated via local HTML/SVG; the project owner directed, reviewed, compiled, tested in-game, and made release decisions; public source URL. Rewrite `docs/releases/2.07.03.md:248` `[b]AI Assisted[/b] — the project owner…` because it describes human work rather than AI assistance: label it `[b]Human direction / verification[/b]` (or explicitly explain the AI-assisted human workflow), and make Nexus checklist step 3 (`docs/releases/2.07.03.md:273-277`) match the final ticked categories. Honest category summary: **AI-Generated Content + AI Media**, with human oversight stated separately (not an “AI Assisted” hedge).

### Nice-to-have (non-blocking)

- Tighten Nexus BBCode `docs/releases/2.07.03.md:235` / `CHANGELOG.md:39` from broad “resolves a multi-gimmick / camp reset race” to tested scope (reported camp/multi-gimmick spot; diagnostics PASS: 3 catches, RESET ignored, GET_RESULT forced 1 at 359 ms) so buyers do not read it as exhaustive all-spots coverage.
- Checklist step 3 (`docs/releases/2.07.03.md:273-277`): give concrete recommended permission values (Forks/parallel versions consistent with MIT “Allow”; AI Modification & Training as the user's explicit choice) instead of only “comfortable publishing”, and note Nexus file-manager MAIN/optional behavior if only one main file is allowed.
- CHANGELOG's release-notes link uses a repo-relative `docs/releases/2.07.03.md` path that is not inside the manual ZIP; point it at the GitHub URL in packaged docs.
- Optional artwork wording “caught ~350 ms after hook”; optional stale GitHub issue #3 text 9→15 hooks via approved `request-text`.

### Post-fix verification — 2026-12-28 (G4 PASS / rebuild)

- **Must-fix 2 verified resolved:** `README.md:193-204`, `CHANGELOG.md:59-71`, and `docs/releases/2.07.03.md:145-155,245-251` now consistently state the majority of C++ source/tests/build scripts/docs was AI-generated, artwork AI-generated, and human direction/review/compilation/in-game testing/release decisions separately; BBCode uses **AI-Generated Content + AI Media** only, and checklist step 3 matches (no “AI Assisted” hedge). Multi-gimmick claim scoped to reported camp spot with diagnostics PASS numbers; CHANGELOG release-notes link fixed to GitHub URL; checklist permissions/MAIN-file caveat added.
- **Rebuilt archives verified at this stage (intermediate; superseded by final `B3CF1E63…` ZIP below):** manual ZIP **104,079 B · SHA-256 `72E4DDF746373B773C87F9292EDBD380EE207B3C423FA449FDA4CA6A4B1141AD`** (5 flat entries; embedded ASI `349D8BFC…`; README equals repo README after newline normalization); DMM ZIP **98,100 B · `62B5AADE…5EE2`** unchanged (3 flat entries).
- **Wording-only must-fix identified at this stage (now resolved — see FINAL SIGN-OFF below):** packaged `README.md:13-14` then still said “Nexus Mods publication is pending the user's manual Nexus upload.” That stale internal process text was replaced with customer-facing distribution wording, the manual ZIP was rebuilt via `scripts\package-release.ps1`, and its final hash `B3CF1E63…D6AD` is verified below. DMM archive unchanged; ASI remains `349D8BFC…`.

### FINAL SIGN-OFF — 2026-12-28 (post-wording fix) — CURRENT VERDICT

**Verdict: FINAL SIGN-OFF — APPROVED FOR PUBLICATION (current and controlling verdict).** The narrow wording must-fix is resolved and the rebuilt archives are verified; version-control will restage this final sign-off into the release snapshot for the security gate.

- **Wording verified:** `README.md:9-16` now says v2.07.03 released, reset-liveness passed on diagnostics `A8689BBF…`, consumer `349D8BFC…` (184,832 B) passed the user's in-game retest (catches work; zero-file activity confirmed — no INI or log created), and the GitHub `v2.07.03` release ships the DMM and manual archives; internal Nexus-upload-pending text is gone. `docs/releases/2.07.03.md:10` status row reads Released — GitHub `v2.07.03` with the same verification facts. Stale-phrase scan clean in README and release notes (STATUS keeps historical log entries and the internal user checklist).
- **Manual ZIP verified:** `CrimsonDesertAutoFishing-2.07.03.zip` — **104,055 B · SHA-256 `B3CF1E63E32D89774135CFAC87F93CE6D8FED134EE11855FD8308F1C86D3D6AD`**; 5 flat entries (ASI 184,832 B, `README.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `CHANGELOG.md`); packaged README matches repo README; ASI remains `349D8BFC9C45C34EC1DC5858C370AE3193B98B847633B1D7613BAD618A300D2E`.
- **DMM ZIP verified:** `CrimsonDesertAutoFishing-2.07.03-DMM.zip` — **98,100 B · SHA-256 `62B5AADE31E894624B7AD21D77DAD770D149929C8761A97050AD21121E695EE2`** unchanged; 3 flat entries (ASI at root + prefixed LICENSE/THIRD_PARTY_NOTICES; no manifest/INI/log).
- **Checksums/docs:** `.sha256` sidecar, `dist\release\2.07.03.sha256.json`, `docs/releases/2.07.03.md` and `docs/STATUS.md` all reference the new manual size/hash; old `72E4DDF7…`/`1F5E20D1…` hashes are gone from current references.
- **Conditions:** publish the exact verified artifacts/snapshot through the security gate; Nexus page remains the user's manual action using the checklist and AI disclosure copy in `docs/releases/2.07.03.md`. Any later change to the ASI or packaged docs requires fresh customer-advocate review; G6 resource profiling remains design-verified/not profiled but no customer-facing performance claim is made. **Approved — customer-advocate final gate satisfied.**
