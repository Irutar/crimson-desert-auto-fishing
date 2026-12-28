# Acceptance Criteria — mod 2.07.03 (consumer release + diagnostics/test profiles)

Testable checklist for **mod 2.07.03** sign-off on game build **2.07.03 / EXE
1.0.0.4090**. **Versioning policy (user directive 2026-12-28):** the mod version
mirrors the supported game build (`kModVersion = "2.07.03"`); future releases
use their game build version.
Every item has a traceability ID (`A1`, `B2`, ...) and a profile tag:

- **`[BOTH]`** — applies to both artifacts.
- **`[DIAG]`** — diagnostics/test build only:
  `dist\diagnostics\CrimsonDesertAutoFishing.asi` +
  `dist\diagnostics\CrimsonDesertAutoFishing.ini` (logging + INI for the
  smoke test/bug reports; never shipped to consumers).
- **`[CONSUMER]`** — consumer release only:
  `dist\CrimsonDesertAutoFishing.asi` (single file, zero-config, zero-log,
  automatic activation, no INI/log).

**Release gates (in order):**
1. Automated checks pass for both profiles — **PASS** at the 2026-12-28 22:25 UTC
   mod 2.07.03 snapshot (reset-liveness fix; 34/33/34/7/24 checks + QA harness;
   see record below).
2. In-game functional test on the `[DIAG]` build — **PASS** on the final
   reset-liveness diagnostics build `A8689BBF…925F` (+ INI) at the
   multi-gimmick camp spot: three consecutive catches, minigame skipped,
   `RESET ignored` + forced `GET_RESULT` at 359 ms (archived log). Superseded:
   the first `E9914E39…` smoke test (2 catches) passed at an isolated spot
   and did not cover interleaved handler ticks; the `8C67…` failure-test log
   identified the reset-liveness bug (see §M).
3. Final `[CONSUMER]` artifact `349D8BFC…0D2E` **retested in game — PASS**:
   user retest passed (catches work; zero-file activity confirmed — no INI or
   log created; `bin64` holds only the consumer ASI). See §N.
4. Product/security sign-offs — **customer-advocate FINAL SIGN-OFF recorded**
   in `docs/product/CUSTOMER_REVIEW.md` ("FINAL SIGN-OFF — APPROVED FOR
   PUBLICATION", exact release snapshot). Release commit/GitHub `v2.07.03`
   release pending the security gate; Nexus Mods publication is the user's
   manual step. G6 resource profiling remains design-verified/not profiled (no
   customer-facing performance claim).

Product policy source: `docs/product/CUSTOMER_REVIEW.md`.

**Import policy amendment (Option 1, 2026-12-28):** both profiles keep static
CRT `/MT` (no `/MD` redistributable DLLs; preserves single-file consumer
design). An empty `/MT` DLL imports `WriteFile`, `FlushFileBuffers`, and
`WriteConsoleW` for UCRT stdio init (verified with an empty `/MT` probe). The
consumer audit therefore allows that fixed CRT-inherent set **only** together
with proof of no mod-code write paths (B2–B4, D5); any other write/create/
delete API fails audit. Non-write CRT imports (e.g. seek-only
`SetFilePointerEx`) are permitted; they are not write/create/delete APIs.

**Current artifact & verification record (mod 2.07.03, reset-liveness fix;
verified 2026-12-28 22:25 UTC / 23:25 CET; reviewer + QA independently re-ran
checks):**

| Artifact | Size (B) | SHA-256 | Automated checks |
| --- | --- | --- | --- |
| `dist\CrimsonDesertAutoFishing.asi` (consumer, mod 2.07.03) | 184,832 | `349D8BFC9C45C34EC1DC5858C370AE3193B98B847633B1D7613BAD618A300D2E` | `check_source` PASS (34); `verify_artifact --profile consumer` PASS (33); `check_consumer_runtime` PASS (7); `check_build_compat` PASS (24, 17/17); QA harness PASS |
| `dist\diagnostics\CrimsonDesertAutoFishing.asi` (mod 2.07.03) | 218,624 | `A8689BBFCF0BC38D7A2A9988ED824F78647773EB142619EF7FC1FCCEA787925F` | `verify_artifact --profile diagnostics` PASS (34); `check_source` PASS (34); QA harness PASS; **in-game PASS** (3 catches) |
| `dist\diagnostics\CrimsonDesertAutoFishing.ini` (mod 2.07.03) | 1,011 | `A7F17575D8A5617D31DCEEDBC8307AFE42C00BD1BB9E551AF4947F16B69314E0` | template present next to diagnostics ASI |

**In-game evidence (issue #6 plus P0 rework) — PASS on diagnostics
`A8689BBF…925F` at the multi-gimmick camp spot:** three catches in one session
(23:20:09, 23:21:48, 23:22:36 local), minigame skipped. Startup:
`VERSION_GUARD: PASS` 17/17, 15 hooks, `READY`, `INPUT_HOOK` installed. Each
catch: `ARM: CATCH_ING p2_flag=0` → `RESET ignored: DEFAULT / LURE_WAIT_NPC
(CATCH_ING live 0–16 ms)` → `CATCH: GET_RESULT forced 1 (orig=0) elapsed=359ms`
→ `EVENT_SKIP: invalid catch event data (evtId=0x1D438D1D evtValBits=0x104)` →
`RESET: CATCH_ING_STATE2 armedFor=359ms eventSent=0`; no `WATCHDOG`;
GlintSpotter normal return to `GimmickOn` (no `97A3697F`). Log archived
(session-local, contains local paths — do not post publicly). Historical:
first `E9914E39…` (pre-split diagnostics mod 0.1.0, 216,576 B) passed 2 catches
at an isolated Challenge spot (single fishing gimmick — did not exercise
interleaved handler ticks). Superseded split builds (`73B3323D…`/
`778C7DFB…` consumer, `8C67…` diagnostics) exposed the reset-liveness bug; the
`8C67…` log classified it (`armedFor` max 31 ms; DEFAULT/LURE_WAIT_NPC resets
interleaved every ~14 ms with CATCH_ING).

These artifacts are **release-ready for GitHub release `v2.07.03`**: gate 3
(consumer `349D…` in-game retest) passed and customer-advocate final sign-off
is recorded; release commit/GitHub release is pending the security gate and
Nexus Mods upload is the user's manual step. `bin64` holds only the final
consumer `349D…` (no INI/log); see A9/N11.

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
- [ ] **A7 [BOTH]** `python tests/check_source.py` passes (34 checks;
      profile-aware: diagnostics assertions for logging/INI/probe strings;
      consumer assertions for no logger/config/probe linkage and fixed
      350/15000 constants) and `python tests/verify_artifact.py` passes on the
      final artifact(s) (consumer 33, diagnostics 34), including
      consumer-specific audit checks.
- [ ] **A8 [BOTH]** Both final artifacts built from the same source snapshot
      (consumer without `AF_DIAGNOSTICS`; diagnostics with `AF_DIAGNOSTICS`)
      and audited (see record above); gates (2)–(4) passed — release-ready
      for GitHub release `v2.07.03`.
- [ ] **A9 [BOTH]** In-game test binary identity recorded: the final
      diagnostics `A8689BBF…925F` (+ INI `A7F17575…14E0`) passed in game at
      the multi-gimmick camp spot (3 catches), and the final consumer
      `349D8BFC…0D2E` passed the user's in-game retest (catches work; zero
      files created; `bin64` holds only the consumer ASI); earlier `E9914E39…`
      (pre-split mod 0.1.0, isolated spot, 2 catches) is historical only;
      superseded pre-liveness builds (`73B3323D…`, `778C7DFB…`, `8C67…`) must
      not be shipped.
- [ ] **A10 [BOTH]** Versioning policy: `kModVersion` = supported game build
      (`2.07.03`); diagnostics banner/log/INI show `2.07.03`; consumer compile
      excludes the version string (verified absent from consumer artifact);
      future releases mirror their game build.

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
      `HOOK: installed`) nor diagnostics probe text (`PROBE:`, `RESET ignored`,
      `CATCH_ING live`), and no URLs/registry/named-pipe/injection strings.
- [ ] **B5 [DIAG]** Diagnostics artifact retains explicit `WriteFile` /
      `FlushFileBuffers` logging imports and log/INI strings plus the
      diagnostics-only probe strings (`PROBE:`, `RESET ignored:`, `CATCH_ING
      live`) (expected; verify separately, `/MT` retained); still no
      URL/registry/network/injection strings.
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
- [ ] **C7 [BOTH]** Bounded retries with fail-closed preserved (P0 hardening):
      `WorkerMain` retries `VerifyGameProfile` up to 3 attempts (400 ms apart;
      2 sleeps); hooks are installed only after a full pass; if all attempts
      fail → zero hooks, silent consumer, per-attempt diagnostics `REFUSED`.
      `InstallFishingHooks` retries up to 10 attempts with backoff
      (150/300/600/1000/1500/2000/2000/3000/3000 ms ≈ 13.55 s); every failed
      attempt is fully rolled back (`MH_DisableHook(MH_ALL_HOOKS)` only if
      enable was attempted → `MH_RemoveHook` × created → `MH_Uninitialize`),
      leaving zero partial hooks on final failure (harness: tamper-negative
      0/15 hooks; guard-retry recovery A/B).
- [ ] **C8 [BOTH]** After `MH_EnableHook(MH_ALL_HOOKS)` succeeds, `HooksPatched`
      re-reads all 15 target opcodes via `SafeRead` and accepts only `E9` or
      `EB`; any mismatch → rollback + retry; never accept an unverified hook
      set. (Disasm: `add al,0x17; test al,0xFD` accepts exactly {E9, EB}.)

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
      `GET_START2`, `BIG_GET_START2`, `LURE_WAIT_NPC` — all ten call
      `state::ResetFromHandler` (liveness-gated, F6); `CATCH_ING`
      (`stateFlag == 2`) calls the unconditional `Reset`.
- [ ] **F2 [BOTH]** `CATCH_ING` arms only on the disarmed→armed transition when
      `stateFlag != 2`; repeated per-tick calls while armed never refresh
      `startMs` or clear `eventSent`; `stateFlag == 2` resets; unreadable flag
      never arms.
- [ ] **F3 [BOTH]** Natural `CHECK_SUCCESS` resets unconditionally; forced
      `CHECK_SUCCESS`/`GET_RESULT` remain armed until a reset hook or watchdog;
      `CANCEL` resets immediately only when the catch is not live (after
      `CATCH_ING` quiet >250 ms) — during a live catch it is ignored (F6).
- [ ] **F4 [BOTH]** All state reads/writes atomic; `Arm` is CAS
      transition-only; elapsed math is unsigned and monotonic.
- [ ] **F5 [CONSUMER]** No runtime enable/disable/config gate in consumer:
      once the version guard passes, the mod arms on every `CATCH_ING`.
- [ ] **F6 [BOTH]** Reset-liveness guard (P0 fix): `hkCatchIng` calls
      `NoteCatchIngTick()` on every invocation (any flag/p2);
      `kCatchLiveWindowMs = 250`; `ResetFromHandler` ignores the reset while
      armed and a `CATCH_ING` tick occurred ≤250 ms ago (diagnostics:
      rate-limited `RESET ignored: <reason> (CATCH_ING live <n>ms …)`);
      otherwise `Reset`. `Reset()` clears the last-tick stamp. Unconditional
      `Reset` only for `CATCH_ING` flag==2, `NATURAL_CATCH`, watchdog.
      Reproduced + fixed in harness: interleaved `CATCH_ING` +
      `DEFAULT`/`LURE_WAIT_NPC` ticks → armed survives ≥350 ms and forces;
      `flag==2` disarms immediately; after a >250 ms `CATCH_ING` quiet gap a
      handler reset applies. Consumer has no probe strings.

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

## M. Manual in-game acceptance — diagnostics/test build `[DIAG]` (issue #6)

**Status: PASS (functional, 2026-12-28)** on the final reset-liveness
diagnostics build `A8689BBF…925F` (+ INI `A7F17575…14E0`) at the multi-gimmick
camp spot: three consecutive catches (23:20:09, 23:21:48, 23:22:36 local),
manual cast + bait → bite → hook → minigame skipped → fish immediately caught.
Log: `VERSION_GUARD PASS 17/17`, 15 hooks, `READY`, `INPUT_HOOK` installed;
each catch `ARM: CATCH_ING p2_flag=0` → `RESET ignored: DEFAULT / LURE_WAIT_NPC
(CATCH_ING live 0–16 ms)` → `CATCH: GET_RESULT forced 1 (orig=0) elapsed=359ms`
→ `EVENT_SKIP` → `RESET: CATCH_ING_STATE2 armedFor=359ms`; no `WATCHDOG`.
Archived (session-local; local paths — do not post publicly). Historical: the
first pass was on pre-split diagnostics `E9914E39…` at an isolated Challenge
spot (2 catches); the `8C67…` failure-test log documented the reset-liveness
bug fixed by M10.

- [ ] **M1** Log shows profile verified + 15 hooks installed; main menu reached without crash — **PASS (observed in archived log)**.
- [ ] **M2** **Cast → bite → hook (manual):** minigame skipped within ~350 ms; fish immediately caught — **PASS** (forced `GET_RESULT` at 359 ms; `EVENT_SKIP` warning observed, event-send path not exercised; `CHECK_SUCCESS` force path not observed).
- [ ] **M3** **Cancel:** cancel/escape during bite/catch → no forced success,
      state resets; immediate recast works.
- [ ] **M4** **Repeated catches:** 3 consecutive catches observed on `A868…`
      (no stuck state/crash; `EVENT_SKIP` fallback each time); 10+ stress not
      yet recorded.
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
- [ ] **M10** Multi-gimmick spot (camp) regression: with other fishing gimmicks
      ticking `DEFAULT`/`LURE_WAIT_NPC` during the catch, `RESET ignored` lines
      appear and the arm survives ≥350 ms → forced `GET_RESULT` 1 at ~359 ms →
      minigame skipped; state returns cleanly (`GimmickOn`); no `97A3697F` fail
      state; no `WATCHDOG`. **PASS on `A868…` (3 catches, 6 `RESET ignored`
      lines).**

## N. Manual in-game acceptance — final consumer binary `[CONSUMER]`

**Status: PASS — user in-game retest of the exact final `[CONSUMER]` artifact
`349D8BFC…0D2E` (184,832 B, in `bin64`)**: catches work; zero-file activity
confirmed — no INI or log created; `bin64` holds only the consumer ASI.
Customer-advocate final sign-off recorded (`docs/product/CUSTOMER_REVIEW.md`).
**Lesson from P0:** every static, artifact, runtime no-file and harness check
passed on builds that failed in game (reset-liveness bug); the in-game
functional pass on the exact consumer hash was therefore the decisive gate
and is mandatory for any future ASI change.

- [ ] **N1** Fresh install of only `CrimsonDesertAutoFishing.asi` (no INI/log)
      into `bin64`; launch reaches main menu without crash; before/after file
      listing shows no INI, no log, no new/modified files; no mod handle held.
- [ ] **N2** First catch (manual cast/bite/hook): minigame skipped within
      ~350 ms; fish caught; reward delivered — automatic activation with no
      config/UI. **PASS (user retest, exact artifact).**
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
- [ ] **N8** Artifact identity recorded: consumer ASI SHA-256
      `349D8BFC9C45C34EC1DC5858C370AE3193B98B847633B1D7613BAD618A300D2E`,
      184,832 B, version `2.07.03`, built from the tagged source; audit
      outputs attached.
- [ ] **N9** Package/docs check (owner outside this folder): consumer package
      contains only the consumer ASI (+ LICENSE/README as chosen), no INI/log/
      diagnostics build; README/release notes state exact filename, loader
      prerequisite, supported build, manual cast/hook, no INI/log, disable/
      uninstall steps, fishing-mod conflict warning.
- [ ] **N10** Product sign-off recorded per `docs/product/CUSTOMER_REVIEW.md`
      §8 (customer-advocate gate). **Recorded — FINAL SIGN-OFF, APPROVED FOR
      PUBLICATION.**
- [ ] **N11** In-game functional gate at the **multi-gimmick camp spot** (where
      the reset-liveness bug manifested) plus an isolated spot: 2+ consecutive
      catches skipped within ~350 ms; no fail state (`97A3697F`); still zero
      files created. (Exact consumer artifact `349D8BFC…0D2E`; see §M M10 for
      the diagnostics reference run.) **PASS — user in-game retest of
      `349D…`: catches work, zero files created.**
