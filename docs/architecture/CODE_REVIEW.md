# Code Review — mod 2.07.03 final consumer build (reset-liveness fix)

Snapshot: 2026-12-28 22:25 UTC (23:25 CET); final-status update 22:48 UTC
(23:48 CET) — G4 PASS, customer-advocate final sign-off. Reviewed: P0
consumer-regression investigation, hook-install/guard retry hardening,
reset-liveness fix
(`src/state.{h,cpp}`, `src/hooks.cpp`, `src/main.cpp`, `src/hooks.h`,
`tests/check_source.py`), rebuilt artifacts, and in-game diagnostics evidence.
Product decision source: `docs/product/CUSTOMER_REVIEW.md`; contract:
`ARCHITECTURE.md`; criteria: `ACCEPTANCE_CRITERIA.md`. Reviewer re-ran the
static/runtime checks and verified hashes/sizes and disassembly independently;
binary-analysis and tester independently verified the same binaries and
behavior.

**Versioning policy (user directive 2026-12-28):** mod version = supported game
build (`kModVersion = "2.07.03"`); future releases mirror their game build.

## Verdict

- **P0 consumer "regression" resolved — not a split/consumer defect.** Root
  cause: the reset-on-any-state-handler policy. At the camp fishing spot the
  game ticks `DEFAULT` and `LURE_WAIT_NPC` handlers interleaved every ~14 ms
  with the active `CATCH_ING` catch (multiple fishing gimmicks in range); each
  reset cleared the armed state before the 350 ms delay elapsed. The earlier
  E991 smoke test ran at an isolated Challenge spot with a single fishing
  gimmick, where only `CATCH_ING` ticked. E991 would have failed at the camp
  spot too. Guard, hooks and input hook were healthy in the failing session.
- **Final diagnostics `A8689BBF…925F`: in-game PASS (functional).** Three
  catches in one session at the camp spot (23:20:09, 23:21:48, 23:22:36 local):
  `ARM: CATCH_ING p2_flag=0` → `RESET ignored: DEFAULT / LURE_WAIT_NPC
  (CATCH_ING live 0–16 ms)` → `CATCH: GET_RESULT forced 1 (orig=0)
  elapsed=359ms` → `EVENT_SKIP` (invalid event globals, fallback as designed) →
  `RESET: CATCH_ING_STATE2 armedFor=359ms`; no `WATCHDOG`; minigame skipped;
  GlintSpotter shows normal return to `GimmickOn` (no `97A3697F` fail state).
  Evidence: `session-state \…\files\qa\liveness-fix-success-2026-12-28.log`
  (local-only; contains local paths — do not post publicly).
- **Final consumer `349D8BFC…0D2E`: in-game PASS — RELEASE-READY for GitHub
  release `v2.07.03`.** User in-game retest passed: catches work; zero-file
  activity confirmed (no INI or log created; `bin64` holds only the consumer
  ASI). Customer-advocate final sign-off recorded
  (`docs/product/CUSTOMER_REVIEW.md`); release commit/GitHub release pending
  the security gate; Nexus Mods upload is the user's manual step. G6 resource
  profiling remains design-verified/not profiled (no customer-facing
  performance claim).

## Artifact identity (verified by reviewer)

| Artifact | Size (B) | SHA-256 (verified) | Status |
| --- | --- | --- | --- |
| `dist\CrimsonDesertAutoFishing.asi` (consumer, mod 2.07.03, reset-liveness fix) | 184,832 | `349D8BFC9C45C34EC1DC5858C370AE3193B98B847633B1D7613BAD618A300D2E` | audited + harness verified; **in-game PASS** (user retest: catches work, zero files created; `bin64` holds only this ASI) |
| `dist\diagnostics\CrimsonDesertAutoFishing.asi` (mod 2.07.03, reset-liveness fix + probe logs) | 218,624 | `A8689BBFCF0BC38D7A2A9988ED824F78647773EB142619EF7FC1FCCEA787925F` | **in-game PASS** (3 catches at camp spot) |
| `dist\diagnostics\CrimsonDesertAutoFishing.ini` (mod 2.07.03) | 1,011 | `A7F17575D8A5617D31DCEEDBC8307AFE42C00BD1BB9E551AF4947F16B69314E0` | template; diagnostics only |

Superseded (do not ship; kept for traceability):

- `778C7DFB…B8D0` consumer / `8C6769E5…2F65` diagnostics — transient-retry
  hardening only (guard 3×400 ms; install 10× backoff + rollback + E9/EB
  read-back); still failed in game at the camp spot (reset-liveness bug
  uncovered; diagnostics failure log archived at
  `session-state \…\files\qa\diagnostics-8C67-failure-test-2026-12-28.log`).
- `73B3323D…7894` consumer / `8C6C4B6A…2FB91` diagnostics — first 2.07.03
  split build; consumer failed at the camp spot (same latent bug).
  (`08CEFB3B…` / `B3AAB55C…` were code-identical rebuilds of these.)
- `E9914E39…E63C7` — pre-split diagnostics mod 0.1.0 (216,576 B); first
  in-game smoke-test PASS (2 catches at the isolated Challenge spot).
- `B94ACE93…` / `EC317185…` / INI `221D8677…` — 20:41 UTC pre-version split.

## P0 incident: root cause and fix review

**Failure signature (`8C67…` diagnostics log, 23:04–23:07 local).**
`VERSION_GUARD: PASS` 17/17, 15/15 `HOOK: installed`, `READY`, `INPUT_HOOK:
installed` (same target `0x1432AC0E0`); during two fish fights 505
`ARM: CATCH_ING` (p2_flag=1 ×501, p2_flag=0 ×4) and 505 `RESET` (DEFAULT ×275,
LURE_WAIT_NPC ×229, CATCH_ING_STATE2 ×1) alternated every ~13–15 ms;
`armedFor` max 31 ms; zero `CATCH:`/`EVENT_SKIP`/`WATCHDOG` lines. GlintSpotter
showed 2+ concurrent `gimmick_tool_fishingneedle` instances at the camp spot
(e.g. B01000A5 player + B010027F 27 m away) vs one (B0100573) at the earlier
Challenge spot. Harness repro (`build\qa\reset_race_repro.py`): interleaved
`CATCH_ING` + `DEFAULT`/`LURE_WAIT_NPC` → not forced; `CATCH_ING`-only →
forced; same result on old and new split builds.

**Fix (both profiles, same source):** reset-liveness guard.
`NoteCatchIngTick()` records `GetTickCount64()` at entry of `hkCatchIng` on
every call; `kCatchLiveWindowMs = 250`; all 10 `AF_RESET_HANDLER` detours call
`state::ResetFromHandler(reason, p1, p2)`, which ignores the reset while armed
and a `CATCH_ING` tick occurred ≤250 ms ago (diagnostics: rate-limited
`RESET ignored: <reason> (CATCH_ING live <n>ms p1=… p2=…)`); otherwise it
calls `Reset`. Unconditional `Reset` remains only for `CATCH_ING` flag==2
(`CATCH_ING_STATE2`), `NATURAL_CATCH` in `hkCheckSuccess`, and the watchdog
(async inline CAS disarm). `Arm()` (transition-only CAS), `IsForceReady()`,
`IsArmed()` unchanged; `Reset()` also clears the last-tick stamp. Disassembly
(consumer): `ResetFromHandler` at `0x2E30` (ignores when `now - lastTick <=
250 ms`, fails closed to reset on `lastTick==0`/clock regress); all 10 detours
call it; direct `Reset` call sites only `hkCatchIng` flag==2 (`0x12C1`) and
`hkCheckSuccess` natural (`0x17FD`); `hkCatchIng` calls `NoteCatchIngTick`
first. Diagnostics-only probe lines (`PROBE:`, `RESET ignored:`) compile out
of the consumer (0 string hits). Tester harness (`qa_harness_full.py`) PASS on
both profiles: interleaved-tick case now forced; flag==2 immediate disarm;
CANCEL after >250 ms quiet disarms; live CANCEL ignored (still forced);
post-reset quiet stays disarmed; tamper-negative 0/15 hooks; consumer zero
files.

**Retained hardening (same build):** guard retry in `WorkerMain` (3 attempts,
400 ms apart, fail closed); hook-install retry wrapper (10 attempts, backoff
150/300/600/1000/1500/2000/2000/3000/3000 ms = 13,550 ms) around
`InstallFishingHooksOnce`; every failed attempt fully rolled back
(`MH_DisableHook(MH_ALL_HOOKS)` only when enable was attempted →
`MH_RemoveHook` × created → `MH_Uninitialize`); after enable, inlined
`HooksPatched` reads all 15 targets via `SafeRead` and accepts only opcode
`E9`/`EB`, else rollback + retry. Binary-wide normalized diff of the hardening
build vs the audited split showed only `WorkerMain` and `InstallFishingHooks`
changed; the liveness build delta was reviewed function-by-function.

**Acceptance mapping (`A868…`, 3 catches):** M1 PASS (startup logged), M2 PASS
(forced `GET_RESULT` at 359 ms; skip observed on all three), M4 partial
(3 consecutive in one session; 10+ stress not run), new M10 PASS
(multi-gimmick camp spot). `EVENT_SKIP` persisted (`evtId=0x1D438D1D`,
`evtValBits=0x104`) — event-send path still unexercised in game; forced
`GET_RESULT` fallback works (not a blocker; track).

## Historical evidence (superseded builds)

- `E9914E39…` (pre-split diagnostics mod 0.1.0) first smoke test PASS: two
  catches at an isolated Challenge spot (`EVENT_SKIP` + forced `GET_RESULT`
  fallback at 359 ms). Its location had a single fishing gimmick, so it never
  exercised the interleaved-handler reset path.
- `73B3323D…` consumer (first 2.07.03 split) and `778C7DFB…` consumer
  (transient-retry hardening) failed in game at the camp spot; the `8C67…`
  diagnostics failure-test log identified the reset-liveness root cause
  (see P0 section above). No split/consumer code defect was found by static,
  disassembly, or harness analysis of those builds.

## Dual-profile implementation review (from 20:41 UTC review; unchanged)

- Consumer link omits `config.cpp`/`logger.cpp`; `AF_DIAGNOSTICS` undefined
  compiles logging/config out (`logger.h` no-op macros discard args before
  formatting/locking); fixed constants 350 ms / 15,000 ms; consumer skips
  self-path/log/INI/config; hooks/state/guard logic identical to diagnostics.
- Option 1 (`/MT` retained): consumer exports only `InitializeASI`; linked
  DLLs `KERNEL32.dll` + `bcrypt.dll`; pinned CRT-owned write-ish imports
  `WriteFile`, `FlushFileBuffers`, `WriteConsoleW`; read-only version-guard
  `CreateFileW`/`ReadFile`/`GetFileSizeEx`/`CloseHandle` (+ seek-only
  `SetFilePointerEx`); no other write/create/delete imports; no log/INI/config
  filename/key/log-marker strings; zero-file runtime host check PASS.
- All prior findings remain fixed: H1 (transition-only arm CAS), H2
  (`senderSlot = p3`), M1 (p4 writable range), M2 (`stateFlag == 2` reset/
  no-arm), M3 (forced paths stay armed until reset/watchdog), M4, M5 (bounded
  input-hook retries / external-jump reject / clean enable failure), M6
  (action-ID validation + fallback hashes), L1 (atomic `g_gameBase`), L3
  (single-flight event send RAII), L9 (event-target readability).

## Automated evidence (reviewer + independent verification, final artifacts)

- `python tests/check_source.py` → PASS (34 checks).
- `python tests/verify_artifact.py --profile consumer` → PASS (33 checks).
- `python tests/verify_artifact.py --profile diagnostics` → PASS (34 checks).
- `python tests/check_consumer_runtime.py` → PASS (7 checks).
- `python tools/check_build_compat.py` → PASS (24 checks, 17/17 prologues).
- QA harness (`session files\qa\qa_harness_full.py`) PASS on both profiles:
  real-DLL worker E2E (15/15 E9), detours, interleaved `CATCH_ING` +
  `DEFAULT`/`LURE_WAIT_NPC` forced (regression case A), flag==2 immediate
  disarm, CANCEL after >250 ms quiet disarm, live CANCEL ignored (forced),
  post-reset quiet stays disarmed, tamper-negative 0/15 hooks, consumer zero
  files.
- Byte scan: consumer exports only `InitializeASI`; imports `KERNEL32.dll` +
  `bcrypt.dll`; zero hits for `PROBE:`, `RESET ignored`, `CATCH_ING live`,
  `VERSION_GUARD`, `REFUSED`, log/INI/config strings; diagnostics contains the
  probe/reset-ignored strings.

## Residual risks / non-blocking notes

- **N1 (Low) — consumer cold-path strings:** version-guard error-detail format
  strings and hook target names remain in the consumer binary; not
  log/INI/config strings, never written/logged; optional hardening.
- **N2 (Low) — worker allocation exceptions:** `VerifyGameProfile` vector/
  string allocations not wrapped in try/catch in `WorkerMain` (OOM-only).
- **N3 (Info — design-verified, not profiled; G6) — startup cost and
  retries:** 326 MB read + SHA-256 (~236–243 ms warm per pass in harnesses)
  runs off the UI thread; not profiled in game (G6 remains design-verified
  only; no customer-facing performance claim). On a mismatched EXE the retry
  guard performs up to 3 read-only hash passes (~+0.8 s) before silent
  refusal; on persistent hook-install failure the worker may live up to
  ~15–18 s before exiting inactive. Fail-closed invariants hold.
- **N4 (Low) — reset-liveness edges:** a >250 ms gap between `CATCH_ING` ticks
  mid-fight lets a stray handler reset clear the arm; the next `CATCH_ING`
  tick re-arms and restarts the 350 ms delay (catch delayed, not broken).
  `CANCEL` during a live catch is ignored and disarms once ticks stop (>250 ms)
  or via watchdog. Accepted trade-off; covered by harness negatives.
- **N5 (Low) — enabled-before-read-back window:** on a failed post-enable
  read-back, hooks are enabled only for the microseconds between
  `MH_EnableHook` and `HooksPatched`, then disabled + removed before retry
  (fail closed at rest; no partial hooks left on final failure).
- **N6 (Info) — behavioral equivalence:** final consumer `349D…` differs from
  the in-game-passed diagnostics `A868…` only by compile-time removal of
  logging/config/probe code (no behavior-visible change; consumer has zero
  probe/log strings, same exports/imports). The in-game gate on the exact
  consumer hash was decisive: during this incident every static and no-file
  check passed while the mod failed in game; final consumer `349D…` then
  passed the user in-game retest.
- **N7 (Observation) — event-send/CHECK_SUCCESS paths unproven in game:**
  `EVENT_SKIP` observed on all catches; forced `GET_RESULT` fallback completes
  the catch at 359 ms. Track in retest logs; not a release blocker.
- **N8 (Info) — host runtime check scope:** exercises consumer startup +
  silent refusal in a non-game host; the in-game zero-file audit was completed
  on the final consumer retest (G4 PASS): no INI/log created; `bin64` holds
  only the consumer ASI.
- **N9 (Info) — loader/process details:** `_beginthreadex` in `DllMain`
  (unchanged; UAL calls `InitializeASI` off-lock); `crashpad_handler.exe` also
  loads the ASI and is refused by the guard (now 3 attempts / 400 ms apart;
  expected, harmless); `SetFilePointerEx` is seek-only CRT import.
- **N10 (Info) — diagnostics probe cosmetic:** `PROBE: PULL_CHECK` prints
  p2/p3 with `%d`; diagnostics-only formatting nit, no functional effect.
- **N11 (Process) — docs/package sync complete:** `docs/testing/TEST_PLAN.md`
  §4/§7, these architecture docs, `docs/STATUS.md`, `README.md`,
  `docs/product/CUSTOMER_REVIEW.md`, and `docs/releases/2.07.03.md` are aligned
  to final artifacts `349D…`/`A868…`/`A7F1…`; release archives rebuilt and
  verified under the customer-advocate final sign-off. Remaining: release
  commit/GitHub `v2.07.03` release through the security gate; Nexus Mods
  upload is the user's manual step.

## Release gates

- **G1 [Done]** Dual-profile compile-time split + Option 1 imports — verified.
- **G2 [Done]** Profile-aware tests + consumer artifact audit on the final
  build — `check_source` 34, `verify_artifact` 33/34,
  `check_consumer_runtime` 7, `check_build_compat` 24 (17/17), QA harness PASS.
- **G3 [Done — PASS on final diagnostics `A8689BBF…925F`]** User in-game test
  at the camp spot (multi-gimmick): three catches, minigame skipped, reset
  liveness confirmed (`RESET ignored` lines; forced `GET_RESULT` at 359 ms).
  Earlier `E991…` pass at the isolated Challenge spot remains historical
  evidence only.
- **G4 [Done — PASS]** Final consumer `349D8BFC…0D2E` (184,832 B) passed the
  user's in-game retest: catches work; zero-file activity confirmed (no INI or
  log created; `bin64` holds only the consumer ASI). `ACCEPTANCE_CRITERIA.md`
  §N status PASS.
- **G5 [Done — PASS]** Host runtime no-file check PASS (7) plus the in-game
  zero-file observation on the exact consumer artifact (G4).
- **G6 [Design-verified, not profiled]** 326 MB version-guard hash runs off
  the UI thread with bounded retries (design review + harness timing only);
  no in-game resource profiling was performed and no customer-facing
  performance claim is made.
- **G7 [Done — docs/package synced + final sign-off]** `TEST_PLAN` §4/§7,
  `docs/architecture/*`, `STATUS.md`, `README.md`, `CUSTOMER_REVIEW.md`,
  release notes, and the rebuilt release archives are aligned to final
  artifacts; customer-advocate **FINAL SIGN-OFF — APPROVED FOR PUBLICATION**
  recorded in `docs/product/CUSTOMER_REVIEW.md`; release commit/GitHub
  `v2.07.03` release pending the security gate; Nexus Mods upload is the
  user's manual step.
- **G8 [Recorded]** Final consumer hash/size `349D8BFC…0D2E` / 184,832 B
  recorded and unchanged; never publish a rebuild without fresh
  audits/retest.

## Doc alignment (this pass)

- `ARCHITECTURE.md`: reset-liveness guard in state machine/hook table/init
  flow/failure modes; guard + install retry hardening; final artifacts/hashes
  and check counts; P0 root cause and in-game evidence; gate status/risks.
- `ACCEPTANCE_CRITERIA.md`: release-gate status (1–4 PASS; customer-advocate
  final sign-off recorded; G6 design-verified/not profiled), final artifact
  record, B4/B5 probe strings, C7/C8 retry/rollback/read-back, F6 liveness
  guard + F1/F3 wording, M status on `A868…` + M10 camp-spot scenario, §N
  PASS on `349D…` + N11 in-game functional gate, gate/lesson note.
- `CODE_REVIEW.md`: this snapshot (final state — consumer `349D…` in-game
  PASS, release-ready for GitHub `v2.07.03`).
