# Architecture — Crimson Desert Auto-Fishing (v0.1.0)

Clean-room ASI mod for **Crimson Desert 2.07.03 / `CrimsonDesert.exe` 1.0.0.4090**.
It skips the reel/struggle minigame after a **manual** cast, bite, and hook; it
does not automate casting or hooking.

v0.1.0 ships **two compile-time build profiles** from one source tree: a
**consumer release** (single ASI, zero-config, zero-log, automatic activation)
and a **diagnostics/test** build (logging + INI, test/support only). See §8.
Product policy source: `docs/product/CUSTOMER_REVIEW.md`.

## 1. Scope and hard constraints

- **In scope (v0.1.0):** detect the catch phase, hold reel inputs, stabilize
  reel physics, send the catch event after a fixed 350 ms settling delay, force
  a successful catch result, and cleanly reset on every exit/cancel/state
  transition. Version guard and 15 s watchdog are always on.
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
| Bootstrap (`WorkerMain`) | `src/main.cpp` | One-shot init: resolve main module base, version guard, install hooks, exit. Consumer: no log/INI I/O. Diagnostics (`AF_DIAGNOSTICS`): open log, load/create INI, log outcome. No UI/hotkey/toggle. |
| Version guard | `src/version_guard.{h,cpp}` | Fixed ImageBase, mapped PE headers (TimeDateStamp, SizeOfImage), on-disk size + SHA-256 (BCrypt), and all 17 16-byte prologues in executable image memory. Any mismatch aborts before any hook exists; silent in consumer, `REFUSED` log in diagnostics. |
| Targets | `src/common.h`, `src/targets.cpp` | Build profile constants, RVA table, verified prologue table, module base `g_gameBase`. Mirrored in `tools/check_build_compat.py`. |
| Internal constants | `src/common.h`, `src/state.cpp` | Fixed `CatchDelayMs = 350` and `WatchdogTimeoutMs = 15000` compiled into both profiles; not customer-configurable. |
| Config (diagnostics only) | `src/config.{h,cpp}` | `AF_DIAGNOSTICS` only: `CrimsonDesertAutoFishing.ini` `[AutoFishing]` parser/creator for testing. Excluded from consumer artifacts; no consumer INI. |
| Logger (diagnostics only) | `src/logger.{h,cpp}` | `AF_DIAGNOSTICS` only: thread-safe append-only `CrimsonDesertAutoFishing.log`, verbose gating, rate limiting. Consumer compiles logging out: `LogWrite*` are no-ops before formatting/locking; no path/handle. |
| Memory safety | `src/memory.h` | `VirtualQuery`-based pointer/range checks (`IsReadableRange`, `IsWritableRange`, `IsGameExecutableRange`, `SafeRead`, `SafeWrite`). |
| State machine | `src/state.{h,cpp}` | Atomic arm/reset/watchdog state shared by all detours; no background thread. Fixed internal delay/watchdog constants. |
| Detours / game interaction | `src/hooks.cpp` | Hook signatures, state resets, reel overrides, pull-check event send, forced result, lazy dynamic input hook. |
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
      target prologues in executable image memory. Any mismatch → silent return,
      zero hooks (fail closed, game behaves vanilla).
   4. `MH_Initialize` → `MH_CreateHook` for all 15 hooks → `MH_EnableHook(MH_ALL_HOOKS)`.
      Any failure → disable/remove created hooks, `MH_Uninitialize`, silent exit.
   5. Worker returns: no handles, files, or threads remain; mod is active
      automatically for any (manual) catch.
3. **Diagnostics/test (`AF_DIAGNOSTICS=1`; `dist\diagnostics\...`):**
   1. Resolve own ASI path → log and INI live next to the diagnostics ASI;
      `LogInit`, load/create INI, apply `VerboseLog` and `state::Configure`.
   2. Same module resolution, version guard, and hook installation as consumer;
      every step logs (`PASS`/`REFUSED`/hook summary/`READY`) for test use.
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
| `CATCH_ING` | `0x14C69E0` | `void* __fastcall(p1, p2)` | Arms on transition (only when disarmed) if `[p2+0x21] != 2`; `stateFlag == 2` never arms and resets. |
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
      │   reset events: HOOK_SET, CANCEL, CASTING, LURE_WAIT,             ▼
      │   LURE_WAIT_NPC, CONTROL_WAIT, DEFAULT, GET_START,        CATCH_DUE (elapsed >= 350 ms)
      │   GET_START2, BIG_GET_START2, CATCH_ING (stateFlag == 2),        │  CHECK_SUCCESS → true
      │   CHECK_SUCCESS (natural)                                         │  GET_RESULT → 1 + cached byte
      │                                                                  │  PULL_CHECK → send event once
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
- Every reset transition clears `eventSent`; repeated catches re-arm cleanly
  from `CATCH_ING`.

## 7. Threading and safety model

- **Detours run on game threads.** Hot-path state is lock-free atomics; no
  locks, allocations, or blocking I/O. Consumer build: zero logging calls
  compiled in (no-op stubs), zero disk I/O. Diagnostics build: transition logs
  only (logger mutex, pre-opened append-only handle), rate-limited per-frame
  messages.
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

Current artifacts (verified 2026-12-28 20:41 UTC, consumer split implemented):

| Artifact | Size (B) | SHA-256 |
| --- | --- | --- |
| `dist\CrimsonDesertAutoFishing.asi` (consumer) | 184,320 | `B94ACE93146EF642746BA8312DCBCAEC9D6289B847B1DE70D0F85F52103BE101` |
| `dist\diagnostics\CrimsonDesertAutoFishing.asi` | 217,088 | `EC317185FE379ACBDA6A6AEAAAD74CB80860197680337D256C4F42BFC39E1119` |
| `dist\diagnostics\CrimsonDesertAutoFishing.ini` | 1,009 | `221D867724A5506B06BE2FB132DB723D4408A0B1781FA03E93FE4601C1633B0B` |

Verified at this snapshot: consumer link omits `config.cpp`/`logger.cpp`;
consumer exports only `InitializeASI`; linked DLLs `KERNEL32.dll` +
`bcrypt.dll`; pinned CRT-owned write-ish imports `WriteFile`,
`FlushFileBuffers`, `WriteConsoleW` (identical in an empty `/MT` probe);
version guard opens the game EXE read-only only; no log/INI/config filename,
key, or log-marker strings in the consumer artifact; runtime no-file check
(separate host process) created/modified zero files. Artifacts are **not
release-ready** until user in-game tests and sign-offs complete.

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
| `MH_Initialize` / create / enable failure | Disable + remove + uninitialize; game untouched; silent in consumer, error log in diagnostics. |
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

- **Consumer release gates pending (user tests + sign-offs):** the automated
  split, artifact audits (consumer 33 / diagnostics 34 / source 30 /
  build-compat 24 / runtime no-file 7 checks PASS), and Option 1 import
  evidence are complete at the 2026-12-28 20:41 UTC snapshot. Still pending: issue #6
  user in-game smoke test on the diagnostics build, mandatory in-game retest
  of the final consumer binary (`B94ACE93…`), 326 MB version-guard startup cost
  measurement in game (off UI thread; not yet measured), resource/FPS/memory
  measurements, consumer docs/package alignment, and product sign-off
  (`docs/product/CUSTOMER_REVIEW.md`). Installed `bin64` is still the older
  pre-split diagnostics build (`E9914E39…`); hook logic is unchanged by the
  split, but record which binary the user smoke-tests (or install
  `dist\diagnostics\` `EC317185…` + INI).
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
  verified; kept out of v0.1.0 rather than shipping an unverified input
  synthesizer.
- **Clean-room boundary:** Fishbane (Nexus 4596) is used only as a public
  feature benchmark (auto-hook, skip fight, faster bites, auto-keep, auto-cast,
  bite timeout, stop key, release big fish). Its permissions forbid reusing
  assets or creating parallel versions, so no Fishbane names, text, config keys,
  or implementation details are mirrored; v0.1.0 stays core-first (skip
  struggle/reel after manual hook).
- **Dynamic vtable hook** assumes the input query slot stays at `vtable[0x40/8]`
  on the verified build; install-once plus pass-through fallback limits blast
  radius if discovery fails.
