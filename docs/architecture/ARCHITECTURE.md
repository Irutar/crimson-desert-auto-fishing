# Architecture — Crimson Desert Auto-Fishing (v0.1.0)

Clean-room ASI mod for **Crimson Desert 2.07.03 / `CrimsonDesert.exe` 1.0.0.4090**.
It skips the reel/struggle minigame after a **manual** cast, bite, and hook; it
does not automate casting or hooking.

## 1. Scope and hard constraints

- **In scope (v0.1.0):** detect the catch phase, hold reel inputs, stabilize
  reel physics, send the catch event after a settling delay, force a successful
  catch result, and cleanly reset on every exit/cancel/state transition.
- **Out of scope:** auto-cast/auto-hook (no verified game-side path; deferred to
  diagnostic build), overlays/UI, external IPC, multi-build support.
- **Constraints:** standalone ASI loaded by the existing Ultimate ASI Loader
  (`winmm.dll`); static MinHook; no network, registry, cross-process, or loader
  tampering; no writes to game files or other mods; fail closed on any mismatch.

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
| Bootstrap (`WorkerMain`) | `src/main.cpp` | One-shot init: open log, load/create config, early-exit if disabled, resolve main module base, version guard, install hooks, log outcome, exit. |
| Version guard | `src/version_guard.{h,cpp}` | Fixed ImageBase, mapped PE headers (TimeDateStamp, SizeOfImage), on-disk size + SHA-256 (BCrypt), and all 17 16-byte prologues in executable image memory. Any mismatch logs a refusal and aborts before any hook exists. |
| Targets | `src/common.h`, `src/targets.cpp` | Build profile constants, RVA table, verified prologue table, module base `g_gameBase`. Mirrored in `tools/check_build_compat.py`. |
| Config | `src/config.{h,cpp}` | `CrimsonDesertAutoFishing.ini` `[AutoFishing]` parser/creator; defaults, type errors → defaults, range clamping, ≤64 KiB cap. |
| Logger | `src/logger.{h,cpp}` | Thread-safe append-only `CrimsonDesertAutoFishing.log`, `VerboseLog` gating, rate limiting for per-frame messages. |
| Memory safety | `src/memory.h` | `VirtualQuery`-based pointer/range checks (`IsReadableRange`, `IsWritableRange`, `IsGameExecutableRange`, `SafeRead`, `SafeWrite`). |
| State machine | `src/state.{h,cpp}` | Atomic arm/reset/watchdog state shared by all detours; no background thread. |
| Detours / game interaction | `src/hooks.cpp` | Hook signatures, state resets, reel overrides, pull-check event send, forced result, lazy dynamic input hook. |
| Hooking engine | `third_party/minhook` | Vendored MinHook, statically linked (BSD-2-Clause), unchanged. |
| Build / offline checks | `scripts/build-mod.bat`, `tools/check_build_compat.py`, `tests/check_source.py`, `tests/verify_artifact.py` | Reproducible MSVC x64 build → `dist/CrimsonDesertAutoFishing.asi`; offline EXE profile/prologue validator (mirrors `src/targets.cpp`); source audit (22 checks) and built-ASI export/import/prologue audit (30 checks). |

## 4. Init / loading flow

1. **UAL loads `CrimsonDesertAutoFishing.asi`** (`winmm.dll` proxy): calls the
   exported `InitializeASI` if present; otherwise `DllMain(DLL_PROCESS_ATTACH)`
   starts the worker. Both paths contend on one atomic flag; the worker runs once.
2. **Worker (off the loader lock, after a short 200 ms loader-settle delay):**
   1. Resolve own ASI path → log and INI live next to the ASI
      (`CrimsonDesertAutoFishing.log` / `.ini`). Open log (`LogInit`).
   2. Load or create INI; apply `VerboseLog` and `state::Configure(...)`.
      `Enabled=0` or `SkipStruggle=0` → log inactive + exit, zero hooks.
   3. `GetModuleHandleW(nullptr)` → main module base `g_gameBase`;
      `GetModuleFileNameW(nullptr)` → EXE path.
   4. Version guard (`VerifyGameProfile`): fixed ImageBase, mapped PE headers,
      size + SHA-256 of the on-disk EXE, then all 17 target prologues in
      executable image memory. Any mismatch → log `REFUSED` + exit, zero hooks.
   5. `MH_Initialize` → `MH_CreateHook` for all 15 hooks → `MH_EnableHook(MH_ALL_HOOKS)`.
      Any failure → disable/remove created hooks, `MH_Uninitialize`, log, exit.
   6. Log `READY`; worker returns (no background thread remains).
3. **Runtime:** hooks check state atomics and config; any unexpected pointer or
   layout passes through to the original function and never throws.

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
  validated (`id != 0 && id <= 0x225`); if invalid, event send is skipped and
  logged (forced success/result still works).
- `0x7011574` `FishingReelPress` action ID, `0x70114C8` `FishingReelRoll`
  action ID: validated; if zero/implausible, fall back to the CDAL hashes
  `0x04EAD8FC` / `0xD93D10D6`.

## 6. State machine (arm / reset / watchdog)

```
                 CATCH_ING (stateFlag != 2, Enabled && SkipStruggle, only when disarmed)
   DISARMED ──────────────────────────────────────────────────────────► ARMED
      ▲                                                                  │  startMs = now, eventSent = false
      │                                                                  │  elapsed = now - startMs
      │   reset events: HOOK_SET, CANCEL, CASTING, LURE_WAIT,             ▼
      │   LURE_WAIT_NPC, CONTROL_WAIT, DEFAULT, GET_START,        CATCH_DUE (elapsed >= CatchDelayMs)
      │   GET_START2, BIG_GET_START2, CATCH_ING (stateFlag == 2),        │  CHECK_SUCCESS → true
      │   CHECK_SUCCESS (natural)                                         │  GET_RESULT → 1 + cached byte
      │                                                                  │  PULL_CHECK → send event once
      └────────────────── watchdog: elapsed > WatchdogTimeoutMs ─────────┘  (any armed state)
```

- Arming uses `std::atomic<bool> armed`, `eventSent`, and `std::atomic<uint64_t> startMs`
  (monotonic `GetTickCount64()`, unsigned subtraction). `Arm` must be a
  transition only: repeated `CATCH_ING` calls while armed must not restart the
  timer or clear `eventSent`.
- `CATCH_DUE` is derived from `armed && elapsed >= CatchDelayMs`; it is not a
  separate flag.
- Forced `CHECK_SUCCESS` and forced `GET_RESULT` stay armed until a reset
  event/hook or the watchdog, so both paths can apply within one catch; natural
  `CHECK_SUCCESS` resets immediately.
- Watchdog is evaluated opportunistically inside tick hooks (`PULL_CHECK`,
  `REEL_TICK_1`, `GET_RESULT`, `CHECK_SUCCESS`), CAS-clears the start stamp and
  disarms only the measured episode, then logs; there is no polling thread.
- `Arm` is a CAS transition only; `g_gameBase` is atomic (`GameBase()`), and
  event send is single-flight (`TryBeginEventSend` + RAII release) with
  `MarkEventSent()` set only after the send completes.
- Every reset transition clears `eventSent`; repeated catches re-arm cleanly
  from `CATCH_ING`.

## 7. Threading and safety model

- **Detours run on game threads.** Hot-path state is lock-free atomics; no
  locks, allocations, or blocking I/O except transition logs (logger mutex,
  pre-opened append-only handle). Per-frame messages use rate-limited logging.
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

## 8. Configuration (defaults and limits)

`CrimsonDesertAutoFishing.ini`, `[AutoFishing]`:

| Key | Default | Range / rule |
| --- | --- | --- |
| `Enabled` | `1` | Master switch; `0` = no hooks installed. |
| `SkipStruggle` | `1` | `0` = mod inactive, no hooks installed (pure vanilla). |
| `CatchDelayMs` | `350` | clamp `0..5000`. Settling delay before event/forced success. |
| `WatchdogTimeoutMs` | `15000` | clamp `1000..120000`. Auto-disarm safety net. |
| `LogCatch` | `1` | One line per catch (event send / forced success). |
| `VerboseLog` | `0` | Extra diagnostics (`LogLevel::Debug`). |

Missing file → created with defaults; unreadable → built-in defaults; invalid
type → default + warn; out-of-range → clamp + warn; unknown keys → warn and
ignore; comments `;`/`#` supported.

## 9. Version / compatibility strategy

- **Fail closed on identity:** size, SHA-256, TimeDateStamp, SizeOfImage must
  match the profile. No bypass flag ships in release builds.
- **Fail closed on layout:** all 17 verified targets must match their 16-byte
  prologues (covers `CHECK_SUCCESS` and both call-only targets); a single
  mismatch refuses the whole hook set.
- **Defense in depth:** every target must also lie in committed executable
  memory inside the main image before MinHook touches it.
- **Update path:** for a new game build, re-derive RVAs/prologues (CDAL IDs
  where available), update `src/common.h` + `src/targets.cpp`, run
  `tools/check_build_compat.py`, rebuild, and re-run manual acceptance.
- **Coexistence:** other fishing ASIs hook the same functions; the mod never
  disables or inspects them and documents "keep only one fishing mod installed".

## 10. Failure modes / fail-closed behavior

| Condition | Behavior |
| --- | --- |
| EXE not found / profile or SHA mismatch | Log `REFUSED`, no hooks, game untouched. |
| Any prologue mismatch / target outside image | Log `REFUSED <name>`, no hooks installed. |
| `MH_Initialize` / create / enable failure | Disable + remove + uninitialize, log error, game untouched. |
| `Enabled=0` | Log inactive, no hooks installed. |
| `SkipStruggle=0` | Log inactive, no hooks installed (pure vanilla). |
| Config unreadable/invalid | Built-in defaults (or clamp) + warn; mod still runs. |
| Null/implausible game pointer or `stateFlag == 2` | Pass through original, disarm, rate-limited warn. |
| Action globals zero/sentinel/implausible (< `0x10000`) | Use fallback hashes `0x04EAD8FC` / `0xD93D10D6`. |
| No catch completes | Watchdog disarms after `WatchdogTimeoutMs` + warn. |
| Input manager/vtable not found | Skip input hook (8 bounded retries, then give up); tick overrides + forced result still apply; rate-limited warn. |
| Event target not readable / invalid event globals | Skip event send + warn; forced success/result still applies. |

## 11. Module boundary rules

- `src/common.h` + `src/targets.cpp` are the single source of truth for RVAs,
  prologues, and the build profile; `tools/check_build_compat.py` mirrors them.
- Config, logger, and memory helpers never include hook/game logic; hooks never
  parse INI or format paths.
- `state.*` has no dependency on MinHook or Win32 (pure atomics + clock), so it
  can be unit-tested or reasoned about independently.
- `third_party/` stays unmodified; all mod behavior lives under `src/`.
- No file in `src/` writes to the game directory except the mod's own INI/log
  next to the ASI.

## 12. Known risks and open decisions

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
