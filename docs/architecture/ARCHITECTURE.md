# Architecture — Crimson Desert Auto-Fishing (mod 2.07.03)

Clean-room ASI mod for **Crimson Desert 2.07.03 / `CrimsonDesert.exe` 1.0.0.4090**.
It skips the reel/struggle minigame after a **manual** cast, bite, and hook; it
does not automate casting or hooking.

**Versioning policy (user directive 2026-12-28):** mod version = supported game
build (`kModVersion = "2.07.03"` for Crimson Desert 2.07.03 / EXE 1.0.0.4090);
future releases mirror their game build. The consumer artifact compiles the
version string out; diagnostics banner/log/INI show `2.07.03`.

Mod 2.07.03 ships **two compile-time build profiles** from one source tree: a
**consumer release** (single ASI, zero-config, zero-log, automatic activation)
and a **diagnostics/test** build (logging + INI, test/support only). See §8.
Product policy source: `docs/product/CUSTOMER_REVIEW.md`.

## 1. Scope and hard constraints

- **In scope (mod 2.07.03):** detect the catch phase, hold reel inputs, stabilize
  reel physics, send the catch event after a fixed 350 ms settling delay, force
  a successful catch result, and cleanly reset on every exit/cancel/state
  transition (reset handlers are liveness-gated so interleaved handler ticks
  from other fishing gimmicks cannot clear an active catch; §6). Version guard
  and 15 s watchdog are always on.
- **Out of scope:** auto-cast/auto-hook (no verified game-side path), in-game
  UI/hotkey/toggle/indicator, consumer configuration options, consumer log
  files, external IPC, multi-build support.
- **Constraints:** standalone ASI loaded by the existing Ultimate ASI Loader
  (`winmm.dll`); static MinHook; no network, registry, cross-process, or loader
  tampering; no writes to game files or other mods; fail closed on any mismatch.
- **Consumer profile constraint:** logging and config are compiled out at build
  time (`AF_DIAGNOSTICS` undefined), not disabled at runtime. The consumer ASI
  performs **no disk writes** and creates no INI/log; its only file I/O is the
  read-only version-guard hash of `CrimsonDesert.exe` (handle closed before
  hooks are enabled).

## 2. Target profile (verified)

| Field | Value |
| --- | --- |
| Executable | `CrimsonDesert.exe` (Steam) |
| Size | `326,183,832` bytes |
| SHA-256 | `0B51531CCD56E3699C6AEE3101171CA3379A506ED5857308C35D35FB7859FE1E` |
| TimeDateStamp / SizeOfImage | `0x6B2386B5` / `0x13C1F000` |
| ImageBase | `0x140000000` (fixed) |

Sections are scrambled (code lives in `.impdata` RX, `.text` is RWX), so every
address is an RVA relative to the main module base and every target is verified
by its 16-byte prologue, never by section name.

## 3. Components and responsibilities

| Component | Files | Responsibility |
| --- | --- | --- |
| Loader entry / worker | `src/main.cpp` | `DllMain` stores the module handle, calls `DisableThreadLibraryCalls`, and starts one worker (`_beginthreadex`); exports only `InitializeASI`. Both paths converge on an idempotent `EnsureWorkerStarted`. No hooking, I/O, or MinHook under the loader lock. |
| Bootstrap (`WorkerMain`) | `src/main.cpp` | One-shot init: resolve main module base, version guard (retried up to 3 attempts, 400 ms apart; fail closed), install hooks (retried up to 10 attempts with backoff, full rollback + E9/EB read-back; §10), exit. Consumer: no log/INI I/O. Diagnostics (`AF_DIAGNOSTICS`): open log, load/create INI, log outcome and probe lines. No UI/hotkey/toggle. |
| Version guard | `src/version_guard.{h,cpp}` | Fixed ImageBase, mapped PE headers (TimeDateStamp, SizeOfImage), on-disk size + SHA-256 (BCrypt), and all 17 16-byte prologues in executable image memory. Any mismatch aborts before any hook exists; silent in consumer, `REFUSED` log in diagnostics. |
| Targets | `src/common.h`, `src/targets.cpp` | Build profile constants, RVA table, verified prologue table, module base `g_gameBase`. Mirrored in `tools/check_build_compat.py`. |
| Internal constants | `src/common.h`, `src/state.cpp` | Fixed `CatchDelayMs = 350` and `WatchdogTimeoutMs = 15000` compiled into both profiles; not customer-configurable. |
| Config (diagnostics only) | `src/config.{h,cpp}` | `AF_DIAGNOSTICS` only: `CrimsonDesertAutoFishing.ini` `[AutoFishing]` parser/creator for testing. Excluded from consumer artifacts; no consumer INI. |
| Logger (diagnostics only) | `src/logger.{h,cpp}` | `AF_DIAGNOSTICS` only: thread-safe append-only `CrimsonDesertAutoFishing.log`, verbose gating, rate limiting. Consumer compiles logging out: `LogWrite*` are no-ops before formatting/locking; no path/handle. |
| Memory safety | `src/memory.h` | `VirtualQuery`-based pointer/range checks (`IsReadableRange`, `IsWritableRange`, `IsGameExecutableRange`, `SafeRead`, `SafeWrite`). |
| State machine | `src/state.{h,cpp}` | Atomic arm/reset/watchdog state shared by all detours; no background thread. Fixed internal delay/watchdog constants. Reset-liveness guard: `NoteCatchIngTick()` + `ResetFromHandler()` (`kCatchLiveWindowMs = 250`) suppress handler resets while a catch is live. |
| Detours / game interaction | `src/hooks.cpp` | Hook signatures, liveness-gated state resets (`ResetFromHandler`), reel overrides, pull-check event send, forced result, lazy dynamic input hook. |
| Hooking engine | `third_party/minhook` | Vendored MinHook, statically linked (BSD-2-Clause), unchanged. |
| Build / offline checks | `scripts/build-mod.bat`, `tools/check_build_compat.py`, `tests/check_source.py`, `tests/verify_artifact.py` | Reproducible MSVC x64 builds → consumer `dist\CrimsonDesertAutoFishing.asi`; diagnostics `dist\diagnostics\CrimsonDesertAutoFishing.asi` + `.ini`. Offline EXE profile/prologue validator (mirrors `src/targets.cpp`); per-profile source and built-ASI audits (consumer: exports/imports/strings/no logging-config). |

## 4. Init / loading flow

1. **UAL loads the ASI** (`winmm.dll` proxy): calls the exported
   `InitializeASI` if present; otherwise `DllMain(DLL_PROCESS_ATTACH)` starts
   the worker. Both paths contend on one atomic flag; the worker runs once, off
   the loader lock, after a short 200 ms loader-settle delay.
2. **Consumer release (`AF_DIAGNOSTICS` undefined; `dist\CrimsonDesertAutoFishing.asi`):**
   1. No log/INI paths or files; no `LogInit`, no `LoadOrCreateConfig`.
   2. `GetModuleHandleW(nullptr)` → main module base `g_gameBase`;
      `GetModuleFileNameW(nullptr)` → EXE path (no file written).
   3. Version guard (`VerifyGameProfile`): fixed ImageBase, mapped PE headers,
      read-only open + size + SHA-256 of the on-disk EXE (handle closed), all 17
      target prologues in executable image memory. Retried up to 3 attempts
      (400 ms apart) to absorb a transient read failure during launch; after
      the last attempt any mismatch → silent return, zero hooks (fail closed,
      game behaves vanilla).
   4. `MH_Initialize` → `MH_CreateHook` for all 15 hooks → `MH_EnableHook(MH_ALL_HOOKS)`
      → read-back (`HooksPatched`: every target must start with `E9`/`EB`).
      The whole attempt is retried up to 10 times with backoff
      (150…3000 ms ≈ 13.55 s, covering the startup hook storm); every failed
      attempt is fully rolled back (disable if enabled → remove created hooks →
      `MH_Uninitialize`). After the final failure: silent exit, zero hooks.
   5. Worker returns: no handles, files, or threads remain; mod is active
      automatically for any (manual) catch.
3. **Diagnostics/test (`AF_DIAGNOSTICS=1`; `dist\diagnostics\...`):**
   1. Resolve own ASI path → log and INI live next to the diagnostics ASI;
      `LogInit`, load/create INI, apply `VerboseLog` and `state::Configure`.
   2. Same module resolution, version guard, and hook installation as consumer
      (same retry semantics); every step logs (`PASS`/`REFUSED` per attempt,
      hook summary/`READY`) plus diagnostics-only `PROBE:` and `RESET ignored:`
      lines for test/field triage.
4. **Runtime (both):** hooks use state atomics and fixed constants; any
   unexpected pointer or layout passes through to the original function and
   never throws. Consumer build has no logging/config calls compiled in.

## 5. Hook table (RVA, verified for 1.0.0.4090)

Signatures below are the **corrected** ones (differences from the reference mod
are intentional and required).

| Name | RVA | Signature | Role |
| --- | --- | --- | --- |
| `CHECK_SUCCESS` | `0x14C1C00` | `bool __fastcall(p1)` (1 arg) | Real `CheckSuccessCatchByFishing` (not `0x14C1C50`). Forces success when armed and `CatchDelayMs` elapsed; natural success disarms. |
| `HOOK_SET` | `0x14C68D0` | `void* __fastcall(p1, p2)` | State reset (hook-in animation / pre-catch). |
| `CATCH_ING` | `0x14C69E0` | `void* __fastcall(p1, p2)` | Records catch liveness (`NoteCatchIngTick` on every call); arms on transition (only when disarmed) if `[p2+0x21] != 2`; `stateFlag == 2` never arms and resets unconditionally (`CATCH_ING_STATE2`). |
| `GET_START` | `0x14C6C80` | `void* __fastcall(p1, p2)` | Landed; reset + catch log (replaces reference's "log only" path). |
| `CONTROL_WAIT` | `0x14C6640` | `void* __fastcall(p1, p2)` | Reset (lure control wait). |
| `CANCEL` | `0x14C70E0` | `void* __fastcall(p1, p2)` | Reset (player cancelled/escaping). |
| `CASTING` | `0x14C5EA0` | `void* __fastcall(p1, p2)` | Reset (new cast began). |
| `LURE_WAIT` | `0x14C6610` | `void* __fastcall(p1, p2)` | Reset (waiting for bite). |
| `DEFAULT` | `0x14C5350` | `void* __fastcall(p1, p2)` | Reset (generic/idle context). |
| `GET_START2` | `0x14C6EC0` | `void* __fastcall(p1, p2)` | Reset (alternate land path). |
| `BIG_GET_START2` | `0x14C6F10` | `void* __fastcall(p1, p2)` | Reset (large-fish land path). |
| `LURE_WAIT_NPC` | `0x14C6670` | `void* __fastcall(p1, p2)` | Reset (NPC/quest fishing variant). |
| `REEL_TICK_1` | `0x14C48A0` | `void __fastcall(p1, p2, p3, p4)` | While armed: `p4+0x82 = 1`, `p4+0x84 = 150*dt` (fallback `4.0f`), fish ctx `[p3+0x28]+0xD0 = 150.0f`, `+0xD4 = 0.5f`. Also discovers input manager for the lazy input hook. |
| `PULL_CHECK` | `0x14C3600` | `void __fastcall(p1, p2, p3, float p4)` — **4th arg in XMM3** | After delay, once: reads event target `[*(p2+0x68)+0x58]`, builds event via `INIT_EVENT`, sends via `SEND_EVENT`. |
| `GET_RESULT` | `0x14C7A90` | `uint8_t __fastcall(p1, p2)` — **2 args** | While armed: returns `1` and sets cached result byte `[*(p2+0x30)+0x90] = 1` so later readers also see success. |
| `SEND_EVENT` | `0x958CBE0` | `void* __fastcall(target, &senderSlot(p3), buf, flags)` | Call-only (never hooked); must receive a pointer to a stack slot holding `p3` (matches game call sites and reference). |
| `INIT_EVENT` | `0x1A17720` | `void __fastcall(outBuf, &desc)` | Call-only (never hooked). |
| Input query | dynamic `vtable[0x40/8]` | `uint8_t __fastcall(inputMgr, uint32_t actionId)` | Installed lazily **once** from `REEL_TICK_1` after validation (bounded retry, max 8 failures); returns `1` while armed for the reel-press/reel-roll action IDs. |

All ten handlers marked "Reset" above route through `state::ResetFromHandler`
(liveness-gated; §6) rather than the unconditional `Reset` — they reset only
when the catch is not live. In the running game, state handlers of nearby
fishing gimmicks tick per frame alongside the player's `CATCH_ING`.

**Runtime data globals** (read at use time, never cached at init — they are
zero in the on-disk image and populated by the game at runtime):

- `0x6ED980C` catch event ID, `0x6ED9810` catch event value (float bits):
  validated (`id != 0 && id <= 0x225`); if invalid, event send is skipped
  (diagnostics: logged; consumer: silent) and forced success/result still works.
- `0x7011574` `FishingReelPress` action ID, `0x70114C8` `FishingReelRoll`
  action ID: validated; if zero/implausible, fall back to the CDAL hashes
  `0x04EAD8FC` / `0xD93D10D6`.

## 6. State machine (arm / reset / watchdog)

```
                 CATCH_ING (stateFlag != 2, only when disarmed; always active in consumer)
   DISARMED ──────────────────────────────────────────────────────────► ARMED
      ▲                                                                  │  startMs = now, eventSent = false
      │                                                                  │  elapsed = now - startMs
      │   handler resets via ResetFromHandler: HOOK_SET, CANCEL,         ▼
      │   CASTING, LURE_WAIT, LURE_WAIT_NPC, CONTROL_WAIT, DEFAULT, CATCH_DUE (elapsed >= 350 ms)
      │   GET_START, GET_START2, BIG_GET_START2 — applied only when the  │  CHECK_SUCCESS → true
      │   catch is not live (no CATCH_ING tick within 250 ms)            │  GET_RESULT → 1 + cached byte
      │   unconditional resets: CATCH_ING (stateFlag == 2),              │  PULL_CHECK → send event once
      │   CHECK_SUCCESS (natural)                                        │
      └────────────────── watchdog: elapsed > 15,000 ms ─────────────────┘  (any armed state)
```

`CatchDue` uses the compiled constant `CatchDelayMs = 350`; the watchdog uses
the compiled constant `WatchdogTimeoutMs = 15000`. Neither is a runtime
setting in the consumer build.

- Arming uses `std::atomic<bool> armed`, `eventSent`, and `std::atomic<uint64_t> startMs`
  (monotonic `GetTickCount64()`, unsigned subtraction). `Arm` must be a
  transition only: repeated `CATCH_ING` calls while armed must not restart the
  timer or clear `eventSent`.
- `CATCH_DUE` is derived from `armed && elapsed >= 350 ms` (`kCatchDelayMs`); it
  is not a separate flag.
- Forced `CHECK_SUCCESS` and forced `GET_RESULT` stay armed until a reset
  event/hook or the watchdog, so both paths can apply within one catch; natural
  `CHECK_SUCCESS` resets immediately.
- Watchdog is evaluated opportunistically inside tick hooks (`PULL_CHECK`,
  `REEL_TICK_1`, `GET_RESULT`, `CHECK_SUCCESS`), CAS-clears the start stamp and
  disarms only the measured episode, then logs (diagnostics only); there is no
  polling thread.
- `Arm` is a CAS transition only; `g_gameBase` is atomic (`GameBase()`), and
  event send is single-flight (`TryBeginEventSend` + RAII release) with
  `MarkEventSent()` set only after the send completes.
- **Reset-liveness guard (P0 fix):** `hkCatchIng` calls `NoteCatchIngTick()`
  on every invocation (any flag, even unreadable `p2`), stamping
  `g_lastCatchIngTickMs` with `GetTickCount64()`. The ten state-handler
  detours call `ResetFromHandler(reason, p1, p2)`: if armed and a `CATCH_ING`
  tick occurred ≤ `kCatchLiveWindowMs` (250 ms) ago, the reset is ignored
  (diagnostics log rate-limited `RESET ignored: <reason> (CATCH_ING live
  <n>ms …)`); otherwise it performs `Reset`. This prevents ambient handler
  ticks (`DEFAULT`, `LURE_WAIT_NPC`, …) that the game interleaves every
  ~14 ms during an active catch from clearing the episode before 350 ms
  (observed at spots with several fishing gimmicks). Unconditional `Reset` is
  reserved for `CATCH_ING` flag==2, `NATURAL_CATCH`, and the watchdog; a
  >250 ms quiet gap in `CATCH_ING` re-enables handler resets.
- Every reset transition clears `eventSent` and the last-tick stamp; repeated
  catches re-arm cleanly from `CATCH_ING`.

## 7. Threading and safety model

- **Detours run on game threads.** Hot-path state is lock-free atomics
  (including the liveness stamp `g_lastCatchIngTickMs`); no locks,
  allocations, or blocking I/O. Consumer build: zero logging calls compiled
  in (no-op stubs), zero disk I/O. Diagnostics build: transition logs only
  (logger mutex, pre-opened append-only handle), rate-limited per-frame
  messages (`RESET ignored`, `PROBE:`).
- **No exceptions** escape a detour (`noexcept`/no throwing STL operations);
  every game pointer dereference of `p2/p3/p4` chains is preceded by
  `IsReadableRange`/`IsWritableRange` and null checks; unexpected layout →
  pass through to the original and reset.
- **Original calls** always go through the MinHook trampoline pointer; detours
  never call the patched address directly (avoids recursion).
- **MinHook** is statically linked and lives in the module; hooks are enabled as
  one batch after all are created; failures unwind completely. The dynamic input
  hook is validated (target inside `CrimsonDesert.exe` executable range, vtable
  pointer readable, external-jump detours rejected) and installed at most once
  with bounded retries (8 failed attempts → give up, input forcing off);
  `MH_EnableHook` failure removes the created hook; it is never retargeted.
- **Loader safety:** no game/hook/config work under the loader lock;
  `InitializeASI` (preferred, called by UAL off-lock) and `DllMain` only
  capture the handle and start the single worker. Shutdown
  (`DLL_PROCESS_DETACH`) does not tear down MinHook (process is exiting; avoids
  dangling trampolines on other threads).
- **No new persistent threads**, no timers, no window/message hooks.

## 8. Build profiles, compile-time isolation, and configuration

Two artifacts from one source tree. The split is **compile-time**
(`AF_DIAGNOSTICS`), never a runtime switch:

| Profile | Macro | Artifacts | Config / INI | Logging |
| --- | --- | --- | --- | --- |
| **Consumer release** | `AF_DIAGNOSTICS` undefined | `dist\CrimsonDesertAutoFishing.asi` (single file, no INI) | none (not compiled in) | none (compiled out) |
| **Diagnostics/test** | `AF_DIAGNOSTICS=1` | `dist\diagnostics\CrimsonDesertAutoFishing.asi` + `dist\diagnostics\CrimsonDesertAutoFishing.ini` | INI (test only) | `CrimsonDesertAutoFishing.log` next to the diagnostics ASI |

Current artifacts (mod 2.07.03, reset-liveness + retry hardening; verified
2026-12-28 22:25 UTC / 23:25 CET):

| Artifact | Size (B) | SHA-256 |
| --- | --- | --- |
| `dist\CrimsonDesertAutoFishing.asi` (consumer, mod 2.07.03, reset-liveness fix) | 184,832 | `349D8BFC9C45C34EC1DC5858C370AE3193B98B847633B1D7613BAD618A300D2E` |
| `dist\diagnostics\CrimsonDesertAutoFishing.asi` (mod 2.07.03, reset-liveness fix + probe logs) | 218,624 | `A8689BBFCF0BC38D7A2A9988ED824F78647773EB142619EF7FC1FCCEA787925F` |
| `dist\diagnostics\CrimsonDesertAutoFishing.ini` (mod 2.07.03) | 1,011 | `A7F17575D8A5617D31DCEEDBC8307AFE42C00BD1BB9E551AF4947F16B69314E0` |

Verified at this snapshot: reset-liveness guard (`NoteCatchIngTick` +
`ResetFromHandler`, `kCatchLiveWindowMs = 250`) in both profiles; guard retry
(3×400 ms) and hook-install retry/rollback/read-back retained; hook/state/
guard semantics otherwise unchanged (only `WorkerMain`, `InstallFishingHooks`,
`ResetFromHandler`/`NoteCatchIngTick` and the reset-handler call sites
changed); consumer contains no `2.07.03`/probe/log strings. Consumer link
omits `config.cpp`/`logger.cpp`; exports only `InitializeASI`; linked DLLs
`KERNEL32.dll` + `bcrypt.dll`; pinned CRT-owned write-ish imports `WriteFile`,
`FlushFileBuffers`, `WriteConsoleW` (identical in an empty `/MT` probe); version
guard opens the game EXE read-only only; no log/INI/config filename/key/
log-marker strings in the consumer artifact; runtime no-file check (separate
host process) created/modified zero files. Checks (reviewer re-run):
`check_source` 34 PASS, `verify_artifact` consumer 33 / diagnostics 34 PASS,
`check_consumer_runtime` 7 PASS, `check_build_compat` 24 PASS (17/17); QA
harness (worker E2E, detours, reset-race A–G, tamper-negative, zero files)
PASS on both profiles.

**In-game evidence — PASS on the reset-liveness diagnostics build
`A8689BBF…925F` at the multi-gimmick camp spot (mod 2.07.03, 3 catches in one
session: 23:20:09 / 23:21:48 / 23:22:36 local):** each catch logged
`ARM: CATCH_ING p2_flag=0` → `RESET ignored: DEFAULT / LURE_WAIT_NPC
(CATCH_ING live 0–16 ms)` → `CATCH: GET_RESULT forced 1 (orig=0)
elapsed=359ms` → `EVENT_SKIP: invalid catch event data
(evtId=0x1D438D1D evtValBits=0x104)` → `RESET: CATCH_ING_STATE2
armedFor=359ms`; startup `VERSION_GUARD: PASS` 17/17, 15 hooks, `READY`,
`INPUT_HOOK` installed; no `WATCHDOG`; GlintSpotter shows normal return to
`GimmickOn` after each hook (no `97A3697F` fail state). Evidence archive:
`session-state \…\files\qa\liveness-fix-success-2026-12-28.log` (local-only;
contains local paths — do not post publicly). The earlier **pre-split
diagnostics build `E9914E39…`** (mod 0.1.0, 216,576 B) passed the first smoke
test (2 catches) at an isolated Challenge spot (single fishing gimmick) — that
location did not exercise interleaved handler ticks. **Final consumer
`349D8BFC…0D2E`** passed the user's in-game retest (catches work; zero-file
activity confirmed — no INI/log created; `bin64` holds only the consumer
ASI); customer-advocate final sign-off is recorded
(`docs/product/CUSTOMER_REVIEW.md`). Artifacts are **release-ready for GitHub
release `v2.07.03`** (release commit/GitHub release pending the security gate;
Nexus Mods upload is the user's manual step; see §12).

**Consumer profile contract (release):**

- No logger/config translation units or objects in the link; `LogWrite*`
  compile to no-ops **before** formatting, locking, or rate-limit bookkeeping;
  no log path is constructed and `LogInit` is never called.
- No INI read, no INI auto-create, no config parser/clamping; no `Enabled`,
  `SkipStruggle`, `CatchDelayMs`, `WatchdogTimeoutMs`, `LogCatch`, or
  `VerboseLog` keys/decisions in the binary.
- Fixed internal constants compiled in code: catch delay **350 ms**, watchdog
  timeout **15,000 ms**. Version guard and watchdog behavior are unchanged.
- **Zero disk writes:** no log/INI creation, no open log handle; the only file
  I/O is the read-only `CrimsonDesert.exe` open/read/hash/close in the version
  guard (`CreateFileW(GENERIC_READ)`), before hooks are enabled. CRT-inherent
  `WriteFile`/`FlushFileBuffers`/`WriteConsoleW` imports are never called by
  mod code (proven by the runtime no-file test).
- Artifact expectations: x64 PE32+ DLL, static CRT `/MT` retained (`/MD` is
  rejected: it would add redistributable DLLs and break the single-file
  design), exports only `InitializeASI`; linked DLLs limited to `KERNEL32.dll`
  (+ `bcrypt.dll` for SHA-256). An empty `/MT` DLL imports `WriteFile`,
  `FlushFileBuffers`, and `WriteConsoleW` for UCRT stdio init (verified with
  an empty `/MT` probe); this fixed CRT-inherent set is acknowledged and
  allowed **only** because no mod-code write path exists (link omits
  `logger.cpp`/`config.cpp`; `AF_DIAGNOSTICS` compiles logging/config out; no
  log/INI/config strings; version guard opens the game EXE read-only). Any
  other write/create/delete import fails audit (non-write CRT imports such as
  seek-only `SetFilePointerEx` are permitted). No log/INI/config filename/key
  or log-marker strings and no URLs/registry/network strings. Cold-path
  version-guard error-detail format strings and hook target names may remain in
  the consumer binary (silent refusal path; no formatting into logs, no I/O);
  gating them is optional hardening. The PE export directory names the module
  (`CrimsonDesertAutoFishing.asi`), which is expected.
- **Activation UX (automatic):** copy `CrimsonDesertAutoFishing.asi` into
  `bin64` (ASI loader presence is a prerequisite; project ships no loader),
  launch the game, play. No menu, hotkey, toggle, overlay, or indicator; the
  skipped reel minigame is the only confirmation. On an unsupported build or
  failed guard the mod is silently inactive (vanilla behavior). Disable =
  close game and rename/remove the ASI; uninstall = delete the ASI (plus any
  leftover INI/log from older test builds). Never install consumer and
  diagnostics ASIs together (they hook the same functions).

**Diagnostics/test profile (test-only, not for consumers):**

- `AF_DIAGNOSTICS` compiles in `logger.cpp` + `config.cpp`; the INI and log
  sit next to the diagnostics ASI. The diagnostics artifact retains explicit
  `WriteFile`/`FlushFileBuffers` logging imports and log/INI strings (expected;
  verified separately from the consumer audit); `/MT` is retained.
- INI keys retained for testing: `Enabled` (default `1`), `SkipStruggle`
  (`1`), `CatchDelayMs` (`350`, clamp `0..5000`), `WatchdogTimeoutMs`
  (`15000`, clamp `1000..120000`), `LogCatch` (`1`), `VerboseLog` (`0`).
  Missing file → created; invalid → default + warn; out-of-range → clamp +
  warn; unknown keys → warn/ignore.
- Startup/hook/catch/refusal/watchdog lines are logged for the smoke test;
  test checks and smoke-test acceptance apply to this profile.

## 9. Version / compatibility strategy

- **Fail closed on identity:** size, SHA-256, TimeDateStamp, SizeOfImage must
  match the profile. No bypass flag ships in either build.
- **Fail closed on layout:** all 17 verified targets must match their 16-byte
  prologues (covers `CHECK_SUCCESS` and both call-only targets); a single
  mismatch refuses the whole hook set.
- **Defense in depth:** every target must also lie in committed executable
  memory inside the main image before MinHook touches it.
- **Silent vs logged refusal:** the consumer build returns silently with zero
  hooks (game behaves vanilla, no file written); the diagnostics build logs
  `REFUSED: executable profile mismatch (...)`.
- **Update path:** for a new game build, re-derive RVAs/prologues (CDAL IDs
  where available), update `src/common.h` + `src/targets.cpp`, run
  `tools/check_build_compat.py`, rebuild both profiles, and re-run acceptance.
- **Coexistence:** other fishing ASIs hook the same functions; the mod never
  disables or inspects them and documents "keep only one fishing mod installed".

## 10. Failure modes / fail-closed behavior

| Condition | Behavior |
| --- | --- |
| EXE not found / profile or SHA mismatch | Zero hooks, game untouched; silent in consumer, `REFUSED` log in diagnostics. |
| Any prologue mismatch / target outside image | Zero hooks installed (no partial set); silent in consumer, `REFUSED <name>` in diagnostics. |
| Transient guard read failure at launch | Guard retried up to 3 attempts (400 ms apart); if a full pass still fails → zero hooks, silent in consumer, per-attempt `REFUSED` log in diagnostics. |
| `MH_Initialize` / create / enable / read-back failure | Attempt retried up to 10× with backoff (≈13.55 s); each failed attempt fully rolled back (disable if enabled → remove created → uninitialize), never leaves partial hooks; game untouched; silent in consumer, per-attempt error log in diagnostics. |
| Other state-handler ticks interleaved with an active catch (`DEFAULT`, `LURE_WAIT_NPC`, …) | Ignored while armed and `CATCH_ING` ticked ≤250 ms ago (`ResetFromHandler`); arm persists; diagnostics log rate-limited `RESET ignored`. |
| Null/implausible game pointer or `stateFlag == 2` | Pass through original, disarm; silent in consumer, rate-limited warn in diagnostics. |
| Action globals zero/sentinel/implausible (< `0x10000`) | Use fallback hashes `0x04EAD8FC` / `0xD93D10D6`. |
| No catch completes | Watchdog disarms after the fixed 15,000 ms + warn (diagnostics). |
| Input manager/vtable not found | Skip input hook (8 bounded retries, then give up); tick overrides + forced result still apply; silent in consumer, rate-limited warn in diagnostics. |
| Event target not readable / invalid event globals | Skip event send; forced success/result still applies; silent in consumer, warn in diagnostics. |
| Diagnostics INI unreadable/invalid (AF_DIAGNOSTICS only) | Built-in defaults (or clamp) + warn; diagnostics build still runs. |

## 11. Module boundary rules

- `src/common.h` + `src/targets.cpp` are the single source of truth for RVAs,
  prologues, build profile, and internal delay/watchdog constants.
- Config, logger, and memory helpers never include hook/game logic; hooks never
  parse INI or format paths. `logger.*` and `config.*` are diagnostics-only and
  must not be linked into the consumer artifact.
- `state.*` has no dependency on MinHook or Win32 (pure atomics + clock), so it
  can be unit-tested or reasoned about independently; internal constants live
  there (no runtime configure dependency in consumer).
- `third_party/` stays unmodified; all mod behavior lives under `src/`.
- Consumer build writes **no files** at all. Diagnostics build writes only its
  own INI/log next to the diagnostics ASI.

## 12. Known risks and open decisions

- **Release status (final):** automated audits on the final build (2.07.03:
  source 34, consumer 33, diagnostics 34, build-compat 24, runtime no-file 7,
  QA harness PASS), the in-game test of the final diagnostics build
  `A8689BBF…925F` at the multi-gimmick camp spot (3 catches, minigame skipped,
  `RESET ignored` + forced `GET_RESULT` at 359 ms), the user's in-game retest
  of the exact final consumer `349D8BFC…0D2E` (catches work; zero-file
  activity confirmed — no INI/log; `bin64` holds only the consumer ASI), and
  customer-advocate final sign-off (`docs/product/CUSTOMER_REVIEW.md`) are
  complete. **Release-ready for GitHub release `v2.07.03`**; release
  commit/GitHub release pending the security gate; Nexus Mods upload is the
  user's manual step. G6 resource profiling remains design-verified only
  (326 MB version-guard hash off the UI thread and bounded retries are
  design-verified; not profiled in game — no customer-facing performance
  claim is made).
- **P0 lesson — in-game functional gate is mandatory:** the consumer failures
  of 2026-12-28 happened while every static, artifact, runtime no-file and
  harness check passed; the cause was a context-dependent game-flow bug
  (reset handlers firing from ticked gimmicks at the camp spot). Only an
  in-game catch on the exact final consumer hash (multi-gimmick + isolated
  spots) closes the gate; static checks cannot substitute.
- **Reset-liveness trade-off:** a >250 ms gap in `CATCH_ING` ticks mid-fight
  lets a stray handler reset clear the arm (next `CATCH_ING` tick re-arms and
  restarts the 350 ms delay); `CANCEL` during a live catch is ignored and
  disarms once ticks stop (>250 ms) or via watchdog. Covered by harness
  negatives; fail-closed at rest.
- **Retry/read-back trade-offs:** guard retry adds up to 2 extra read-only
  hash passes (~0.8 s) on a mismatched EXE before silent refusal; persistent
  hook-install failure can keep the worker alive ~15–18 s before exiting
  inactive; on a failed post-enable read-back hooks are enabled only for the
  microseconds between `MH_EnableHook` and `HooksPatched`, then removed.
- **Observation — event-send path unproven in game:** every log so far (E991
  and `A868…`, all catches) showed `EVENT_SKIP: invalid catch event data
  (evtId=0x1D438D1D evtValBits=0x104)`; the catch completed via the forced
  `GET_RESULT` fallback (I1 as designed). The `INIT_EVENT`/`SEND_EVENT` path
  and the forced `CHECK_SUCCESS` path remain unexercised in game; not a
  release blocker (catch succeeds via fallback), track in retest logs.
- **Consumer cold-path strings:** version-guard error-detail format strings
  (`version_guard.cpp` `Format`/`error` paths) and hook target names remain in
  the consumer binary; they are never written to disk or formatted into a log
  and are not log/INI/config strings, but optional hardening can compile them
  out under `AF_DIAGNOSTICS` too. `VerifyGameProfile` allocations are not
  wrapped in try/catch in `WorkerMain` (OOM-only theoretical crash path).
- **Silent fail-closed UX:** since the consumer has no log/UI, a game patch or
  wrong build makes the mod silently inactive; this is intentional and must be
  stated in consumer documentation (owned outside this folder).
- **RVA drift per patch:** mitigated by the guard; every game update requires a
  new verified profile (expected cadence).
- **Runtime-initialized globals:** event/action IDs and the input vtable are
  unavailable at load; all validation is therefore lazy at first use.
- **Auto-cast/auto-hook** needs a game-side action-injection path not yet
  verified; kept out of mod 2.07.03 rather than shipping an unverified input
  synthesizer.
- **Clean-room boundary:** Fishbane (Nexus 4596) is used only as a public
  feature benchmark (auto-hook, skip fight, faster bites, auto-keep, auto-cast,
  bite timeout, stop key, release big fish). Its permissions forbid reusing
  assets or creating parallel versions, so no Fishbane names, text, config keys,
  or implementation details are mirrored; mod 2.07.03 stays core-first (skip
  struggle/reel after manual hook).
- **Dynamic vtable hook** assumes the input query slot stays at `vtable[0x40/8]`
  on the verified build; install-once plus pass-through fallback limits blast
  radius if discovery fails.
