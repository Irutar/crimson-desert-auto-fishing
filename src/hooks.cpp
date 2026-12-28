#include "hooks.h"

#include <windows.h>

#include <MinHook.h>

#include <atomic>
#include <cstdint>
#ifdef AF_DIAGNOSTICS
#include <cstdio>
#endif
#include <cstring>
#include <mutex>

#include "common.h"
#include "logger.h"
#include "memory.h"
#include "state.h"

namespace af {
namespace {

// ---------------------------------------------------------------------------
// Original function signatures / trampolines
// ---------------------------------------------------------------------------

using FnStateHandler = void(__fastcall*)(void* p1, void* p2);
using FnReelTick = void(__fastcall*)(void* p1, void* p2, void* p3, void* p4);
using FnPullCheck = void(__fastcall*)(void* p1, void* p2, void* p3, float f4);
using FnCheckSuccess = uint8_t(__fastcall*)(int64_t p1);
using FnGetResult = uint8_t(__fastcall*)(void* p1, void* p2);
using FnInitEvent = void(__fastcall*)(void* outBuf, void* desc);
using FnSendEvent = void(__fastcall*)(int64_t eventTarget, void* out8, void* eventBuf, int64_t flags);
using FnIsInputActive = uint8_t(__fastcall*)(void* inputMgr, uint32_t actionId);

FnStateHandler oHookSet = nullptr;
FnStateHandler oCatchIng = nullptr;
FnStateHandler oGetStart = nullptr;
FnStateHandler oControlWait = nullptr;
FnStateHandler oCancel = nullptr;
FnStateHandler oCasting = nullptr;
FnStateHandler oLureWait = nullptr;
FnStateHandler oDefault = nullptr;
FnStateHandler oGetStart2 = nullptr;
FnStateHandler oBigGetStart2 = nullptr;
FnStateHandler oLureWaitNpc = nullptr;
FnReelTick oReelTick1 = nullptr;
FnPullCheck oPullCheck = nullptr;
FnCheckSuccess oCheckSuccess = nullptr;
FnGetResult oGetResult = nullptr;
FnIsInputActive oIsInputActive = nullptr;

// Verified call targets used directly by hkPullCheck (not hooked).
FnInitEvent oInitEvent = nullptr;
FnSendEvent oSendEvent = nullptr;

// ---------------------------------------------------------------------------
// State handler detours: reset the armed state, then call the original.
// The reset is liveness-gated (ResetFromHandler): while the game keeps ticking
// CATCH_ING, other handler calls interleaved alongside the active catch
// (observed: DEFAULT / LURE_WAIT_NPC every ~14 ms from ambient fishing
// gimmicks) do not disarm the catch episode.
// ---------------------------------------------------------------------------

#define AF_RESET_HANDLER(NAME, REASON, ORIGINAL)                                      \
    static void __fastcall hk##NAME(void* p1, void* p2) noexcept {                    \
        state::ResetFromHandler(REASON, p1, p2);                                      \
        ORIGINAL(p1, p2);                                                             \
    }

AF_RESET_HANDLER(HookSet, "HOOK_SET", oHookSet)
AF_RESET_HANDLER(GetStart, "GET_START", oGetStart)
AF_RESET_HANDLER(ControlWait, "CONTROL_WAIT", oControlWait)
AF_RESET_HANDLER(Cancel, "CANCEL", oCancel)
AF_RESET_HANDLER(Casting, "CASTING", oCasting)
AF_RESET_HANDLER(LureWait, "LURE_WAIT", oLureWait)
AF_RESET_HANDLER(Default, "DEFAULT", oDefault)
AF_RESET_HANDLER(GetStart2, "GET_START2", oGetStart2)
AF_RESET_HANDLER(BigGetStart2, "BIG_GET_START2", oBigGetStart2)
AF_RESET_HANDLER(LureWaitNpc, "LURE_WAIT_NPC", oLureWaitNpc)

#undef AF_RESET_HANDLER

// ---------------------------------------------------------------------------
// CATCH_ING: per-tick update handler for the catch state. Every invocation
// marks the catch state live; arms once on the disarmed -> armed transition;
// flag 2 means "no catch" and resets any active episode immediately.
// ---------------------------------------------------------------------------

static void __fastcall hkCatchIng(void* p1, void* p2) noexcept {
    state::NoteCatchIngTick();

    if (p2 != nullptr) {
        uint8_t flag = 0;
        if (SafeRead(reinterpret_cast<const char*>(p2) + 0x21, flag)) {
            if (flag == 2) {
                state::Reset("CATCH_ING_STATE2");
            } else if (state::Arm("CATCH_ING", static_cast<int>(flag))) {
#ifdef AF_DIAGNOSTICS
                LogWrite(LogLevel::Info, "PROBE: CATCH_ING armed flag=%d p1=0x%llX p2=0x%llX",
                         static_cast<int>(flag),
                         static_cast<unsigned long long>(reinterpret_cast<uintptr_t>(p1)),
                         static_cast<unsigned long long>(reinterpret_cast<uintptr_t>(p2)));
#endif
            }
        } else {
            LogWrite(LogLevel::Debug, "CATCH_ING: state flag at p2+0x21 is unreadable; not arming");
        }
    }
    oCatchIng(p1, p2);
}

// ---------------------------------------------------------------------------
// Dynamic input vtable hook (IsInputActive): installed lazily from REEL_TICK_1.
// ---------------------------------------------------------------------------

enum InputHookState : int {
    kInputHookUntried = 0,
    kInputHookInstalling = 1,
    kInputHookInstalled = 2,
    kInputHookGaveUp = 3,  // bounded retries exhausted; input forcing stays off
};

constexpr uint64_t kInputHookRetryIntervalMs = 1000;
constexpr int kMaxInputHookInstallFailures = 8;
constexpr uint32_t kMinPlausibleActionId = 0x10000u;

std::atomic<int> g_inputHookState{kInputHookUntried};
std::mutex g_inputHookMutex;
std::atomic<uint64_t> g_inputHookLastAttemptMs{0};
int g_inputHookInstallFailures = 0;  // guarded by g_inputHookMutex

// Reads a runtime action-ID hash global; falls back to the CDAL hash when the
// global holds an uninitialized/sentinel/implausible value. The addresses lie
// inside the verified game image (mapped .tls data), and this runs on the
// input-query hot path, so the read is a direct volatile load.
uint32_t ReadActionIdGlobal(uintptr_t base, uint32_t rva, uint32_t fallback) {
    if (base == 0) return fallback;
    const uint32_t value = *reinterpret_cast<volatile uint32_t*>(base + rva);
    if (value == 0 || value == 0xFFFFu || value == 0xFFFFFFFFu || value < kMinPlausibleActionId) return fallback;
    return value;
}

static uint8_t __fastcall hkIsInputActive(void* inputMgr, uint32_t actionId) noexcept {
    const uintptr_t base = GameBase();
    if (base != 0 && state::IsArmed()) {
        const uint32_t pressId = ReadActionIdGlobal(base, rva::kReelPressActionId, kFallbackReelPressActionId);
        const uint32_t rollId = ReadActionIdGlobal(base, rva::kReelRollActionId, kFallbackReelRollActionId);
        if (actionId != 0 && actionId != 0xFFFFFFFFu && (actionId == pressId || actionId == rollId)) {
            return 1;
        }
    }
    if (oIsInputActive != nullptr) {
        return oIsInputActive(inputMgr, actionId);
    }
    return 0;
}

// Walks p3+0x18 -> +0x20 -> +0x28 != 0 -> +0x20 -> +0x10 -> vtable[0x40/8].
bool ResolveInputVtableTarget(void* p3, void** outTarget) {
    void* a = nullptr;
    if (!SafeRead(reinterpret_cast<const char*>(p3) + 0x18, a) || !IsPlausibleUserPtr(a)) return false;

    void* v = nullptr;
    if (!SafeRead(reinterpret_cast<const char*>(a) + 0x20, v) || !IsPlausibleUserPtr(v)) return false;

    int32_t v28 = 0;
    if (!SafeRead(reinterpret_cast<const char*>(v) + 0x28, v28) || v28 == 0) return false;

    void* w = nullptr;
    if (!SafeRead(reinterpret_cast<const char*>(v) + 0x20, w) || !IsPlausibleUserPtr(w)) return false;

    void* obj = nullptr;
    if (!SafeRead(reinterpret_cast<const char*>(w) + 0x10, obj) || !IsPlausibleUserPtr(obj)) return false;

    void** vtable = nullptr;
    if (!SafeRead(obj, vtable) || !IsPlausibleUserPtr(vtable)) return false;

    void* target = nullptr;
    if (!SafeRead(reinterpret_cast<const char*>(vtable) + kInputVtableSlotOffset, target) ||
        !IsPlausibleUserPtr(target)) {
        return false;
    }
    *outTarget = target;
    return true;
}

// True when the target starts with a jmp rel32 whose destination lies outside
// the game image: that indicates another module's detour sitting on the vtable
// slot. In-image jmp thunks are legitimate and stay hookable.
bool IsExternalJumpDetour(uintptr_t target) {
    uint8_t opcode = 0;
    if (!SafeRead(reinterpret_cast<const void*>(target), opcode) || opcode != 0xE9) return false;
    int32_t displacement = 0;
    if (!SafeRead(reinterpret_cast<const void*>(target + 1), displacement)) return false;
    const int64_t destination = static_cast<int64_t>(target) + 5 + static_cast<int64_t>(displacement);
    if (destination <= 0) return true;
    const uintptr_t destAddress = static_cast<uintptr_t>(destination);
    const uintptr_t base = GameBase();
    return !(destAddress >= base && destAddress < base + profile::kSizeOfImage);
}

#ifdef AF_DIAGNOSTICS
// Diagnostics builds format a human-readable failure reason for the log.
#define AF_INPUT_HOOK_FAIL(...)                                                     \
    do {                                                                            \
        char afInputFailReason[192];                                                \
        _snprintf_s(afInputFailReason, sizeof(afInputFailReason), _TRUNCATE, __VA_ARGS__); \
        RecordInputHookInstallFailure(afInputFailReason);                           \
    } while (false)
#else
// Consumer build: no diagnostic reason strings are compiled in.
#define AF_INPUT_HOOK_FAIL(...) RecordInputHookInstallFailure(nullptr)
#endif

// Called with g_inputHookMutex held.
void RecordInputHookInstallFailure(const char* reason) {
    (void)reason;
    ++g_inputHookInstallFailures;
    if (g_inputHookInstallFailures >= kMaxInputHookInstallFailures) {
        g_inputHookState.store(kInputHookGaveUp, std::memory_order_release);
        LogWrite(LogLevel::Warn,
                 "INPUT_HOOK: giving up after %d failed install attempts (last reason: %s); input forcing disabled",
                 g_inputHookInstallFailures, reason);
        return;
    }
    g_inputHookState.store(kInputHookUntried, std::memory_order_release);
    LogWriteRateLimited("input_hook_fail", 5000, LogLevel::Warn,
                        "INPUT_HOOK: install failed (%s); attempt %d/%d, will retry", reason,
                        g_inputHookInstallFailures, kMaxInputHookInstallFailures);
}

void TryInstallInputHookImpl(void* p3) {
    if (g_inputHookState.load(std::memory_order_acquire) != kInputHookUntried) return;

    const uint64_t now = GetTickCount64();
    const uint64_t stamp = (now == 0) ? 1 : now;
    uint64_t last = g_inputHookLastAttemptMs.load(std::memory_order_relaxed);
    if (last != 0 && now >= last && (now - last) < kInputHookRetryIntervalMs) return;
    if (!g_inputHookLastAttemptMs.compare_exchange_strong(last, stamp, std::memory_order_acq_rel)) return;

    std::lock_guard<std::mutex> lock(g_inputHookMutex);
    if (g_inputHookState.load(std::memory_order_acquire) != kInputHookUntried) return;
    g_inputHookState.store(kInputHookInstalling, std::memory_order_release);

    void* target = nullptr;
    if (!ResolveInputVtableTarget(p3, &target)) {
        // Chain not ready yet (normal outside an active reel tick); retry later.
        g_inputHookState.store(kInputHookUntried, std::memory_order_release);
        LogWrite(LogLevel::Debug, "INPUT_HOOK: input chain not ready; will retry");
        return;
    }

    const uintptr_t targetAddress = reinterpret_cast<uintptr_t>(target);

    if (targetAddress == reinterpret_cast<uintptr_t>(&hkIsInputActive)) {
        g_inputHookState.store(kInputHookInstalled, std::memory_order_release);
        LogWrite(LogLevel::Info, "INPUT_HOOK: vtable target is already our detour; nothing to do");
        return;
    }
    if (!IsGameExecutableAddress(GameBase(), profile::kSizeOfImage, targetAddress)) {
        AF_INPUT_HOOK_FAIL("vtable target 0x%llX is not game executable memory",
                           static_cast<unsigned long long>(targetAddress));
        return;
    }
    if (IsExternalJumpDetour(targetAddress)) {
        AF_INPUT_HOOK_FAIL("vtable target 0x%llX jumps outside the game image (already hooked?)",
                           static_cast<unsigned long long>(targetAddress));
        return;
    }

    MH_STATUS status = MH_CreateHook(reinterpret_cast<LPVOID>(targetAddress),
                                     reinterpret_cast<LPVOID>(&hkIsInputActive),
                                     reinterpret_cast<LPVOID*>(&oIsInputActive));
    if (status != MH_OK) {
        AF_INPUT_HOOK_FAIL("MH_CreateHook failed target=0x%llX status=%s",
                           static_cast<unsigned long long>(targetAddress), MH_StatusToString(status));
        return;
    }

    status = MH_EnableHook(reinterpret_cast<LPVOID>(targetAddress));
    if (status != MH_OK) {
        // Never leave a created-but-disabled hook behind; free it so a retry
        // starts clean.
        MH_RemoveHook(reinterpret_cast<LPVOID>(targetAddress));
        oIsInputActive = nullptr;
        AF_INPUT_HOOK_FAIL("MH_EnableHook failed target=0x%llX status=%s (hook removed)",
                           static_cast<unsigned long long>(targetAddress), MH_StatusToString(status));
        return;
    }

    g_inputHookState.store(kInputHookInstalled, std::memory_order_release);
    LogWrite(LogLevel::Info, "INPUT_HOOK: installed vtable target=0x%llX (RVA 0x%llX)",
             static_cast<unsigned long long>(targetAddress),
             static_cast<unsigned long long>(targetAddress - GameBase()));
}

void TryInstallInputHook(void* p3) noexcept {
    try {
        TryInstallInputHookImpl(p3);
    } catch (...) {
        // Never let an exception escape into the game; allow a later retry
        // unless the hook was already installed.
        int expected = kInputHookInstalling;
        g_inputHookState.compare_exchange_strong(expected, kInputHookUntried, std::memory_order_acq_rel);
    }
}

// ---------------------------------------------------------------------------
// REEL_TICK_1: drive the reel minigame to an instant, stable "full" state.
// ---------------------------------------------------------------------------

static void __fastcall hkReelTick1(void* p1, void* p2, void* p3, void* p4) noexcept {
    oReelTick1(p1, p2, p3, p4);

    if (p3 != nullptr) {
        TryInstallInputHook(p3);
    }

    state::CheckWatchdog("REEL_TICK_1");

    if (p3 == nullptr || p4 == nullptr || !state::IsArmed()) return;

    float dt = 0.0f;
    int64_t fishCtx = 0;
    if (!SafeRead(reinterpret_cast<const char*>(p3) + 0x24, dt)) return;
    if (!SafeRead(reinterpret_cast<const char*>(p3) + 0x28, fishCtx)) return;

    char* reel = reinterpret_cast<char*>(p4);
    if (!IsWritableRange(reel + 0x82, 6)) {
        LogWriteRateLimited("reel_write_skip", 5000, LogLevel::Warn,
                            "REEL_TICK_1: p4 write range is not writable; skipping forced reel state");
        return;
    }
    *reinterpret_cast<uint8_t*>(reel + 0x82) = 1;
    *reinterpret_cast<float*>(reel + 0x84) = (dt > 0.0f) ? (150.0f * dt) : 4.0f;

    if (fishCtx != 0) {
        char* fish = reinterpret_cast<char*>(static_cast<uintptr_t>(fishCtx));
        if (IsWritableRange(fish + 0xD0, sizeof(float) * 2)) {
            *reinterpret_cast<float*>(fish + 0xD0) = 150.0f;
            *reinterpret_cast<float*>(fish + 0xD4) = 0.5f;
        }
    }
}

// ---------------------------------------------------------------------------
// PULL_CHECK: emit the catch event once the settle delay has elapsed.
// ---------------------------------------------------------------------------

struct CatchEventDesc {
    uint32_t low;
    uint32_t evtId;
    float evtVal;
    uint32_t pad;
};

// Releases the in-flight event-send claim on every exit path.
struct EventSendScope {
    ~EventSendScope() {
        state::EndEventSend();
    }
};

static void __fastcall hkPullCheck(void* p1, void* p2, void* p3, float f4) noexcept {
    oPullCheck(p1, p2, p3, f4);

    state::CheckWatchdog("PULL_CHECK");

#ifdef AF_DIAGNOSTICS
    if (state::IsArmed()) {
        uint64_t probeElapsed = 0;
        const bool ready = state::IsForceReady(&probeElapsed);
        LogWriteRateLimited("probe_pull_check", 250, LogLevel::Info,
                            "PROBE: PULL_CHECK armed=1 ready=%d elapsed=%llums eventSent=%d p2=%d p3=%d",
                            ready ? 1 : 0, static_cast<unsigned long long>(probeElapsed),
                            state::IsEventSent() ? 1 : 0, p2 != nullptr ? 1 : 0, p3 != nullptr ? 1 : 0);
    }
#endif

    if (p2 == nullptr || p3 == nullptr || state::IsEventSent()) return;
    uint64_t elapsed = 0;
    if (!state::IsForceReady(&elapsed)) return;
    // Only one thread may assemble/send the catch event at a time.
    if (!state::TryBeginEventSend()) return;
    EventSendScope sendScope;
    if (state::IsEventSent()) return;

    int64_t comp = 0;
    if (!SafeRead(reinterpret_cast<const char*>(p2) + 0x68, comp) || comp == 0) return;
    int64_t eventTarget = 0;
    if (!SafeRead(reinterpret_cast<const char*>(static_cast<uintptr_t>(comp)) + 0x58, eventTarget) ||
        eventTarget == 0) {
        return;
    }
    if (!IsReadableRange(reinterpret_cast<const void*>(static_cast<uintptr_t>(eventTarget)), 16)) {
        LogWriteRateLimited("event_target_bad", 5000, LogLevel::Warn,
                            "EVENT_SKIP: event target 0x%llX is not readable memory; skipped",
                            static_cast<unsigned long long>(static_cast<uintptr_t>(eventTarget)));
        return;
    }

    uint32_t evtId = 0;
    uint32_t evtValBits = 0;
    const uintptr_t base = GameBase();
    const bool globalsReadable =
        SafeRead(reinterpret_cast<const void*>(base + rva::kEventId), evtId) &&
        SafeRead(reinterpret_cast<const void*>(base + rva::kEventValueBits), evtValBits);
    const bool valid = globalsReadable && evtId != 0 && evtId != 0xFFFFFFFFu && evtValBits != 0xFFFFFFFFu &&
                       evtId <= kMaxEventId;
    if (!valid) {
#ifdef AF_DIAGNOSTICS
        if (state::TryClaimEventInvalidLog()) {
            LogWrite(LogLevel::Warn, "EVENT_SKIP: invalid catch event data (evtId=0x%X evtValBits=0x%X); skipped",
                     evtId, evtValBits);
        }
#endif
        return;
    }

    float evtVal = 0.0f;
    std::memcpy(&evtVal, &evtValBits, sizeof(evtVal));

    alignas(16) uint8_t eventBuf[256]{};
    CatchEventDesc desc{0xFFFFu, evtId, evtVal, 0};

    FnInitEvent fnInit = oInitEvent;
    FnSendEvent fnSend = oSendEvent;
    if (fnInit == nullptr || fnSend == nullptr) return;

    // Second SEND_EVENT argument is a write-only 8-byte out slot; seed it with
    // p3 to mirror the game's call sites (the callee never reads it).
    int64_t senderSlot = static_cast<int64_t>(reinterpret_cast<uintptr_t>(p3));
    fnInit(eventBuf, &desc);
    fnSend(eventTarget, &senderSlot, eventBuf, 0);
    state::MarkEventSent();

#ifdef AF_DIAGNOSTICS
    if (state::ShouldLogCatch()) {
        const LogLevel level = state::TryClaimCatchLog() ? LogLevel::Info : LogLevel::Debug;
        LogWrite(level, "CATCH: event sent evtId=0x%X evtVal=%.4f elapsed=%llums", evtId, evtVal,
                 static_cast<unsigned long long>(state::ElapsedMs()));
    }
#endif
}

// ---------------------------------------------------------------------------
// CHECK_SUCCESS: force the catch to succeed once the settle delay elapsed.
// Returns uint8_t (bool in AL); never widen the return type.
// ---------------------------------------------------------------------------

static uint8_t __fastcall hkCheckSuccess(int64_t p1) noexcept {
    const uint8_t orig = oCheckSuccess(p1);
    if (orig != 0) {
        state::Reset("NATURAL_CATCH");
        return orig;
    }

    state::CheckWatchdog("CHECK_SUCCESS");

    uint64_t elapsed = 0;
    const bool ready = state::IsForceReady(&elapsed);
#ifdef AF_DIAGNOSTICS
    if (state::IsArmed()) {
        LogWriteRateLimited("probe_check_success", 250, LogLevel::Info,
                            "PROBE: CHECK_SUCCESS armed=1 orig=%u ready=%d elapsed=%llums",
                            static_cast<unsigned>(orig), ready ? 1 : 0,
                            static_cast<unsigned long long>(elapsed));
    }
#endif
    if (ready) {
#ifdef AF_DIAGNOSTICS
        if (state::ShouldLogCatch()) {
            const LogLevel level = state::TryClaimCatchLog() ? LogLevel::Info : LogLevel::Debug;
            LogWrite(level, "CATCH: CHECK_SUCCESS forced 1 elapsed=%llums",
                     static_cast<unsigned long long>(elapsed));
        }
#endif
        return 1;
    }
    return 0;
}

// ---------------------------------------------------------------------------
// GET_RESULT: force a successful result once the settle delay elapsed.
// ---------------------------------------------------------------------------

static uint8_t __fastcall hkGetResult(void* p1, void* p2) noexcept {
    const uint8_t orig = oGetResult(p1, p2);

    state::CheckWatchdog("GET_RESULT");

    uint64_t elapsed = 0;
    const bool ready = state::IsForceReady(&elapsed);
#ifdef AF_DIAGNOSTICS
    if (state::IsArmed()) {
        LogWriteRateLimited("probe_get_result", 250, LogLevel::Info,
                            "PROBE: GET_RESULT armed=1 orig=%u ready=%d elapsed=%llums",
                            static_cast<unsigned>(orig), ready ? 1 : 0,
                            static_cast<unsigned long long>(elapsed));
    }
#endif
    if (ready) {
        if (p2 != nullptr) {
            uint64_t inner = 0;
            if (SafeRead(reinterpret_cast<const char*>(p2) + 0x30, inner) && inner != 0) {
                SafeWrite<uint8_t>(reinterpret_cast<char*>(static_cast<uintptr_t>(inner)) + 0x90,
                                   static_cast<uint8_t>(1));
            }
        }
#ifdef AF_DIAGNOSTICS
        if (state::ShouldLogCatch()) {
            const LogLevel level = state::TryClaimCatchLog() ? LogLevel::Info : LogLevel::Debug;
            LogWrite(level, "CATCH: GET_RESULT forced 1 (orig=%u) elapsed=%llums",
                     static_cast<unsigned>(orig), static_cast<unsigned long long>(elapsed));
        }
#endif
        return 1;
    }
    return orig;
}

// ---------------------------------------------------------------------------
// Hook installation
// ---------------------------------------------------------------------------

struct HookSpec {
    const char* name;
    uint32_t rva;
    LPVOID detour;
    LPVOID* original;
};

const HookSpec kHookSpecs[] = {
    {"CHECK_SUCCESS", rva::kCheckSuccess, reinterpret_cast<LPVOID>(&hkCheckSuccess),
     reinterpret_cast<LPVOID*>(&oCheckSuccess)},
    {"HOOK_SET", rva::kHookSet, reinterpret_cast<LPVOID>(&hkHookSet), reinterpret_cast<LPVOID*>(&oHookSet)},
    {"CATCH_ING", rva::kCatchIng, reinterpret_cast<LPVOID>(&hkCatchIng), reinterpret_cast<LPVOID*>(&oCatchIng)},
    {"GET_START", rva::kGetStart, reinterpret_cast<LPVOID>(&hkGetStart), reinterpret_cast<LPVOID*>(&oGetStart)},
    {"CONTROL_WAIT", rva::kControlWait, reinterpret_cast<LPVOID>(&hkControlWait),
     reinterpret_cast<LPVOID*>(&oControlWait)},
    {"CANCEL", rva::kCancel, reinterpret_cast<LPVOID>(&hkCancel), reinterpret_cast<LPVOID*>(&oCancel)},
    {"CASTING", rva::kCasting, reinterpret_cast<LPVOID>(&hkCasting), reinterpret_cast<LPVOID*>(&oCasting)},
    {"LURE_WAIT", rva::kLureWait, reinterpret_cast<LPVOID>(&hkLureWait), reinterpret_cast<LPVOID*>(&oLureWait)},
    {"DEFAULT", rva::kDefault, reinterpret_cast<LPVOID>(&hkDefault), reinterpret_cast<LPVOID*>(&oDefault)},
    {"GET_START2", rva::kGetStart2, reinterpret_cast<LPVOID>(&hkGetStart2), reinterpret_cast<LPVOID*>(&oGetStart2)},
    {"BIG_GET_START2", rva::kBigGetStart2, reinterpret_cast<LPVOID>(&hkBigGetStart2),
     reinterpret_cast<LPVOID*>(&oBigGetStart2)},
    {"LURE_WAIT_NPC", rva::kLureWaitNpc, reinterpret_cast<LPVOID>(&hkLureWaitNpc),
     reinterpret_cast<LPVOID*>(&oLureWaitNpc)},
    {"REEL_TICK_1", rva::kReelTick1, reinterpret_cast<LPVOID>(&hkReelTick1), reinterpret_cast<LPVOID*>(&oReelTick1)},
    {"PULL_CHECK", rva::kPullCheck, reinterpret_cast<LPVOID>(&hkPullCheck), reinterpret_cast<LPVOID*>(&oPullCheck)},
    {"GET_RESULT", rva::kGetResult, reinterpret_cast<LPVOID>(&hkGetResult), reinterpret_cast<LPVOID*>(&oGetResult)},
};

// Installation is retried a bounded number of times with backoff: in the game
// process MH_CreateHook/MH_EnableHook can fail transiently while other ASI
// mods run their own thread-suspending hook installers at startup. Every
// failed attempt is fully rolled back, and a completed enable is verified by
// reading the patched target opcodes back before it is accepted.
constexpr int kHookInstallMaxAttempts = 10;
constexpr DWORD kHookInstallRetryDelaysMs[] = {150, 300, 600, 1000, 1500, 2000, 2000, 3000, 3000};

// True when every hooked target starts with a MinHook jump: E9 rel32, or EB
// short jump when MinHook placed the rel32 relay above the target.
bool HooksPatched(uintptr_t base) {
    for (const HookSpec& spec : kHookSpecs) {
        uint8_t opcode = 0;
        if (!SafeRead(reinterpret_cast<const void*>(base + spec.rva), opcode)) return false;
        if (opcode != 0xE9 && opcode != 0xEB) return false;
    }
    return true;
}

void RollbackHooks(uintptr_t base, size_t created, bool disableAll) {
    if (disableAll) {
        const MH_STATUS disableStatus = MH_DisableHook(MH_ALL_HOOKS);
        if (disableStatus != MH_OK && disableStatus != MH_ERROR_DISABLED) {
            LogWrite(LogLevel::Warn, "HOOK: cleanup MH_DisableHook(MH_ALL_HOOKS) returned %s",
                     MH_StatusToString(disableStatus));
        }
    }
    for (size_t i = 0; i < created; ++i) {
        const MH_STATUS removeStatus = MH_RemoveHook(reinterpret_cast<LPVOID>(base + kHookSpecs[i].rva));
        if (removeStatus != MH_OK) {
            LogWrite(LogLevel::Warn, "HOOK: cleanup MH_RemoveHook failed name=%s status=%s", kHookSpecs[i].name,
                     MH_StatusToString(removeStatus));
        }
    }
    const MH_STATUS uninitStatus = MH_Uninitialize();
    if (uninitStatus != MH_OK) {
        LogWrite(LogLevel::Warn, "HOOK: cleanup MH_Uninitialize returned %s", MH_StatusToString(uninitStatus));
    }
}

bool InstallFishingHooksOnce() {
    const uintptr_t base = GameBase();
    if (base == 0) {
        LogWrite(LogLevel::Error, "HOOK: game module base is not resolved; refusing to install hooks");
        return false;
    }

    MH_STATUS status = MH_Initialize();
    if (status != MH_OK && status != MH_ERROR_ALREADY_INITIALIZED) {
        LogWrite(LogLevel::Error, "HOOK: MH_Initialize failed: %s", MH_StatusToString(status));
        return false;
    }

    oInitEvent = reinterpret_cast<FnInitEvent>(base + rva::kInitEvent);
    oSendEvent = reinterpret_cast<FnSendEvent>(base + rva::kSendEvent);

    const size_t hookCount = sizeof(kHookSpecs) / sizeof(kHookSpecs[0]);
    size_t created = 0;
    bool ok = true;
    bool enableAttempted = false;

    for (size_t i = 0; i < hookCount; ++i) {
        const HookSpec& spec = kHookSpecs[i];
        LPVOID target = reinterpret_cast<LPVOID>(base + spec.rva);
        const MH_STATUS createStatus = MH_CreateHook(target, spec.detour, spec.original);
        if (createStatus != MH_OK) {
            LogWrite(LogLevel::Error, "HOOK: MH_CreateHook failed name=%s rva=0x%X status=%s", spec.name, spec.rva,
                     MH_StatusToString(createStatus));
            ok = false;
            break;
        }
        ++created;
        if (*spec.original == nullptr) {
            LogWrite(LogLevel::Error, "HOOK: MH_CreateHook returned a null trampoline name=%s rva=0x%X", spec.name,
                     spec.rva);
            ok = false;
            break;
        }
        LogWrite(LogLevel::Debug, "HOOK: created name=%s rva=0x%X", spec.name, spec.rva);
    }

    if (ok) {
        enableAttempted = true;
        const MH_STATUS enableStatus = MH_EnableHook(MH_ALL_HOOKS);
        if (enableStatus != MH_OK) {
            LogWrite(LogLevel::Error, "HOOK: MH_EnableHook(MH_ALL_HOOKS) failed: %s", MH_StatusToString(enableStatus));
            ok = false;
        } else if (!HooksPatched(base)) {
            LogWrite(LogLevel::Error, "HOOK: enable verification failed; not every target carries the detour jump");
            ok = false;
        }
    }

    if (!ok) {
        RollbackHooks(base, created, enableAttempted);
        return false;
    }

#ifdef AF_DIAGNOSTICS
    for (size_t i = 0; i < hookCount; ++i) {
        const HookSpec& spec = kHookSpecs[i];
        LogWrite(LogLevel::Info, "HOOK: installed %s @ RVA 0x%X (target=0x%llX)", spec.name, spec.rva,
                 static_cast<unsigned long long>(base + spec.rva));
    }
    LogWrite(LogLevel::Info,
             "HOOK: %zu detour hooks enabled; call targets verified: INIT_EVENT @ RVA 0x%X, SEND_EVENT @ RVA 0x%X",
             hookCount, rva::kInitEvent, rva::kSendEvent);
#endif
    return true;
}

}  // namespace

bool InstallFishingHooks() {
    constexpr size_t kDelayCount = sizeof(kHookInstallRetryDelaysMs) / sizeof(kHookInstallRetryDelaysMs[0]);
    for (int attempt = 1; attempt <= kHookInstallMaxAttempts; ++attempt) {
        if (attempt > 1) {
            const size_t delayIndex = static_cast<size_t>(attempt - 2) < kDelayCount
                                          ? static_cast<size_t>(attempt - 2)
                                          : kDelayCount - 1;
            const DWORD delay = kHookInstallRetryDelaysMs[delayIndex];
            LogWrite(LogLevel::Warn, "HOOK: install attempt %d/%d failed; retrying in %lums", attempt - 1,
                     kHookInstallMaxAttempts, delay);
            Sleep(delay);
        }
        if (InstallFishingHooksOnce()) return true;
    }
    LogWrite(LogLevel::Error, "HOOK: hook installation failed after %d attempts; mod inactive",
             kHookInstallMaxAttempts);
    return false;
}

}  // namespace af
