# Code Review — v0.1.0 FINAL

Snapshot: 2026-12-28 20:55 UTC. Final source reviewed: `src/hooks.cpp`
(25,394 B), `src/state.{h,cpp}`, `src/main.cpp` (5,764 B), `src/common.h`
(3,536 B), `src/targets.cpp` (2,739 B), `src/version_guard.{h,cpp}`,
`src/config.{h,cpp}`, `src/logger.{h,cpp}`, `src/memory.h`, `src/text.h`.

Artifact verified by reviewer:
`dist/CrimsonDesertAutoFishing.asi` — 216,576 bytes, SHA-256
`E9914E39C1AA3CAD034FCD4A9614C15F782007A8A3AA9714683AE02E466E63C7`
(final rebuild after the F3 `scripts/build-mod.bat` hardening; the earlier
`F825A18A...E16543` hash is stale — same size, different PE timestamp);
`dist/CrimsonDesertAutoFishing.ini` — 726 bytes.

Automated evidence re-run by reviewer on the final tree:
- `python tests/check_source.py` → PASS (22 checks), exit 0.
- `python tests/verify_artifact.py` → PASS (30 checks), exit 0; exports (1):
  `InitializeASI`; imports: `bcrypt.dll` (7) + `kernel32.dll` (97) only;
  17/17 prologues present in the artifact.
- `dumpbin /exports` → only `InitializeASI`; `/imports` → `KERNEL32.dll`,
  `bcrypt.dll` only (independent confirmation).
- Implementer-reported `tools/check_build_compat.py` → 24 checks PASS
  (not re-run here: hashes the 326 MB EXE; prior run showed 17/17 prologues).

## Final verdict

**APPROVED — ready for in-game smoke test (issue #6).** Both High findings and
all six Medium findings from the 20:50 review are fixed with sound
implementations; a regression pass over the changed areas found no new High or
Medium issues. Remaining items are Low/informational and do not block manual
acceptance testing.

## Resolved findings (confirmed in final source)

- **H1 fixed** — `state::Arm` (`src/state.cpp:69-87`) is a transition-only CAS
  (`g_armed` false→true). Repeated per-tick `CATCH_ING` calls while armed are
  ignored (rate-limited Debug) and never reset `g_catchStartMs` or `eventSent`.
  Binary-analysis confirmed `CATCH_ING` (`0x14C69E0`) is per-tick, so this was
  required.
- **H2 fixed** — `hkPullCheck` (`src/hooks.cpp:345-351, 400-402`) returns early if
  `p3 == nullptr`, seeds `int64_t senderSlot = (int64_t)p3`, and passes
  `&senderSlot`. Binary-analysis confirmed the SEND_EVENT 8-byte out slot is
  write-only (zeroed or `p3` both safe); `p3` matches native seeding.
- **M1 fixed** — `hkReelTick1` (`src/hooks.cpp:309-316`) checks
  `IsWritableRange(reel + 0x82, 6)` (covers `0x82..0x87`) before writing
  `+0x82`/`+0x84`; fish ctx write remains range-checked.
- **M2 fixed** — `hkCatchIng` (`src/hooks.cpp:84-101`) requires a successful
  `SafeRead` of `[p2+0x21]`; `flag == 2` calls `state::Reset("CATCH_ING_STATE2")`
  and never arms; unreadable flag → Debug log, no arm.
- **M3 accepted** — forced `CHECK_SUCCESS`/`GET_RESULT` stay armed until a reset
  hook or watchdog (documented in `ARCHITECTURE.md` §6); natural
  `CHECK_SUCCESS` and `CANCEL` reset.
- **M4 fixed** — `src/main.cpp:93-101` logs `Enabled=0` and `SkipStruggle=0`
  separately; both install no hooks.
- **M5 fixed** — input hook: `kMaxInputHookInstallFailures = 8`
  (`src/hooks.cpp:112, 191-204`) → `kInputHookGaveUp` (warn, input forcing
  off, tick overrides + forced result still work); `IsExternalJumpDetour`
  (`src/hooks.cpp:178-189`) rejects only `E9 jmp rel32` targets outside the
  game image (in-image thunks stay hookable); `MH_EnableHook` failure calls
  `MH_RemoveHook` and nulls `oIsInputActive`; self-detour target recognized;
  `TryInstallInputHook` wraps in try/catch (`src/hooks.cpp:278-289`).
- **M6 fixed** — `ReadActionIdGlobal` (`src/hooks.cpp:124-130`) rejects
  `0`, `0xFFFF`, `0xFFFFFFFF`, `< 0x10000` and uses fallback hashes
  `0x04EAD8FC` / `0xD93D10D6`; `actionId` itself rejects `0` / `0xFFFFFFFF`.
- **L1 fixed** — `g_gameBase` is `std::atomic<uintptr_t>` with `GameBase()`
  acquire load (`src/common.h:71-75`); worker stores with release
  (`src/main.cpp:108`).
- **L3 fixed** — `TryBeginEventSend()` CAS + `EventSendScope` RAII destructor
  (`src/state.cpp:129-136`, `src/hooks.cpp:339-356`) ensures one in-flight send
  and releases on every return path; re-checks `IsEventSent()` after claiming.
- **L9 fixed** — `IsReadableRange(eventTarget, 16)` before `SEND_EVENT`
  (`src/hooks.cpp:365-370`).
- **noexcept** — all detours (`AF_RESET_HANDLER` macro, `hkCatchIng`,
  `hkIsInputActive`, `hkReelTick1`, `hkPullCheck`, `hkCheckSuccess`,
  `hkGetResult`) are `noexcept`; only locking path (`TryInstallInputHookImpl`)
  is guarded by try/catch in `TryInstallInputHook`.

## Regression analysis of the fixes

- **Arm CAS ordering** (`state.cpp:69-87`): `g_armed=true` is published before
  `g_catchStartMs` is stored; any concurrent `IsForceReady` sees `start == 0`
  and returns false for at most one tick. All disarm paths (`Reset`, watchdog)
  clear `g_catchStartMs`, so a stale start never survives a full
  arm/disarm cycle. A concurrent `Reset` racing `Arm` can leave
  `armed=false` with a stored `startMs`; harmless because every reader checks
  `armed` first and the next `Arm` overwrites it. OK.
- **Watchdog CAS** (`state.cpp:104-126`): CAS `start(old)→0`, then CAS
  `armed(true)→false`. Eliminates the common re-arm race, but a `Reset` + `Arm`
  on another thread between the two CASes can still let the watchdog disarm the
  fresh episode — see R1 (Low, theoretical).
- **Event-send RAII**: `EventSendScope` lives in the same scope as every return
  after the successful claim, so `EndEventSend()` always runs; no stuck
  `g_eventSending`. `Reset()` does not invalidate an in-flight claim — see R2.
- **Input hook retry/cleanup**: chain-not-ready does not consume one of the 8
  attempts; real failures do; give-up is terminal; failed enable removes the
  created hook; retry cadence is 1 s with mutex-protected state. No leak or
  retry storm.
- **Init-once**: `EnsureWorkerStarted` CAS (`main.cpp:125-136`) makes
  `InitializeASI` (`main.cpp:151-153`) and `DllMain` (`main.cpp:139-149`)
  converge on one worker; failed thread start resets the flag for a later
  attempt. Version guard still runs before `InstallFishingHooks`
  (`main.cpp:110-115`); on refusal no hooks exist and no detour can read the
  stored `g_gameBase`.
- **Version guard** (`version_guard.cpp`, unchanged 10,826 B): disk size +
  SHA-256, fixed ImageBase, mapped PE headers, 17/17 executable-range 16-byte
  prologues, `REFUSED` on any mismatch; still fail-closed.
- **Signatures** unchanged from prior verified pass: `CHECK_SUCCESS`
  `0x14C1C00` 1-arg `uint8_t`; `PULL_CHECK` float in XMM3; `GET_RESULT`
  2-arg with `[*(p2+0x30)+0x90] = 1` via `SafeWrite`.

## Remaining issues (Low / informational; non-blocking)

**R1 (Low) — watchdog ABA window** `src/state.cpp:116-121`.
The watchdog clears `g_catchStartMs` (CAS) and then clears `g_armed` (CAS) as
two separate atomics. If another thread performs `Reset` then `Arm` between
those two operations, the second CAS can disarm the new episode. Fixing this
exactly needs one packed atomic (`{epoch, armed}`) or a generation counter.
Requires concurrent state transitions during a watchdog expiry; single-threaded
game dispatch makes it theoretical.

**R2 (Low) — in-flight event send not tied to episode**
`src/state.cpp:90-102, 148-150`, `src/hooks.cpp:402-404`.
`Reset()` neither clears `g_eventSending` nor bumps an epoch; if an old
`hkPullCheck` send completes after a `Reset` + new `Arm`, `MarkEventSent()`
sets `eventSent` for the new episode and suppresses its event. Only possible
with cross-thread reset+arm during a send; optional epoch token in the send
claim.

**R3 (Low) — `_beginthreadex` from `DllMain`** `src/main.cpp:125-136`.
CRT call under loader lock (common in ASI mods; UAL calls `InitializeASI`
off-lock). `CreateThread` or `InitializeASI`-only would be marginally cleaner.

**R4 (Low) — `kMinPlausibleActionId = 0x10000` heuristic**
`src/hooks.cpp:113, 127`. Both CDAL fallback hashes are far above `0x10000`,
so runtime hash values pass; confirm observed runtime action IDs during the
smoke test for completeness.

**R5 (Info) — `tools/check_build_compat.py` validates the game EXE only.**
ASI export/import/forbidden-string audit is now covered by
`tests/verify_artifact.py` (30 checks) and `dumpbin`; docs aligned.

**R6 (Info) — state-handler detours typed `void`** (not forwarding RAX).
Disassembly tails show no computed return value (last call is a destructor);
harmless.

**R7 (Info) — `EventSendScope`/`std::lock_guard` under `noexcept`.** A
`std::system_error` from `std::mutex::lock` inside a `noexcept` detour would
terminate; practically impossible for these locks, noted only for completeness.

## Doc alignment

- `ARCHITECTURE.md` updated to final behavior: transition-only arming, bounded
  input-hook retry/give-up, external-jump rejection, event-target readability
  check, action-ID sentinel/fallback rule, atomic `g_gameBase`, single-flight
  event send.
- `ACCEPTANCE_CRITERIA.md` already matches: `SkipStruggle=0` = no hooks,
  `check_build_compat.py` = EXE validator, artifact audit via
  `tests/verify_artifact.py`/dumpbin.

## Open items

None blocking. After issue #6 in-game smoke test, record results in
`docs/STATUS.md` and re-check R1/R2 only if multi-threaded state changes are
observed in logs.

