#include "state.h"

#include <windows.h>

#include <atomic>

#include "logger.h"

namespace af {
namespace state {
namespace {

std::atomic<bool> g_armed{false};
std::atomic<uint64_t> g_catchStartMs{0};
std::atomic<bool> g_eventSent{false};
std::atomic<bool> g_eventSending{false};
std::atomic<bool> g_catchLogged{false};
std::atomic<bool> g_eventInvalidLogged{false};

std::atomic<uint32_t> g_catchDelayMs{350};
std::atomic<uint32_t> g_watchdogTimeoutMs{15000};
std::atomic<bool> g_logCatch{true};

uint64_t NowMs() {
    return GetTickCount64();
}

}  // namespace

void Configure(uint32_t catchDelayMs, uint32_t watchdogTimeoutMs, bool logCatch) {
    g_catchDelayMs.store(catchDelayMs, std::memory_order_relaxed);
    g_watchdogTimeoutMs.store(watchdogTimeoutMs, std::memory_order_relaxed);
    g_logCatch.store(logCatch, std::memory_order_relaxed);
}

bool ShouldLogCatch() {
    return g_logCatch.load(std::memory_order_relaxed);
}

bool IsArmed() {
    return g_armed.load(std::memory_order_acquire);
}

bool IsEventSent() {
    return g_eventSent.load(std::memory_order_acquire);
}

uint64_t ElapsedMs() {
    if (!g_armed.load(std::memory_order_acquire)) return 0;
    const uint64_t start = g_catchStartMs.load(std::memory_order_relaxed);
    if (start == 0) return 0;
    const uint64_t now = NowMs();
    if (now < start) return 0;
    return now - start;
}

bool IsForceReady(uint64_t* elapsedMsOut) {
    if (!g_armed.load(std::memory_order_acquire)) return false;
    const uint64_t start = g_catchStartMs.load(std::memory_order_relaxed);
    if (start == 0) return false;
    const uint64_t now = NowMs();
    if (now < start) return false;
    const uint64_t elapsed = now - start;
    if (elapsed < g_catchDelayMs.load(std::memory_order_relaxed)) return false;
    if (elapsedMsOut != nullptr) *elapsedMsOut = elapsed;
    return true;
}

bool Arm(const char* reason, int p2Flag) {
    // CATCH_ING is a per-tick state handler, so this must be a transition only:
    // when already armed, leave startMs/eventSent untouched for this episode.
    bool expected = false;
    if (!g_armed.compare_exchange_strong(expected, true, std::memory_order_acq_rel)) {
        // CATCH_ING ticks repeatedly while the state is active; keep verbose
        // diagnostics about ignored re-arms rate-limited.
        LogWriteRateLimited("arm_ignored", 1000, LogLevel::Debug, "ARM: %s ignored (already armed) p2_flag=%d",
                            reason, p2Flag);
        return false;
    }

    const uint64_t now = NowMs();
    g_eventSent.store(false, std::memory_order_relaxed);
    g_catchLogged.store(false, std::memory_order_relaxed);
    g_eventInvalidLogged.store(false, std::memory_order_relaxed);
    g_catchStartMs.store(now == 0 ? 1 : now, std::memory_order_relaxed);
    LogWrite(LogLevel::Info, "ARM: %s p2_flag=%d", reason, p2Flag);
    return true;
}

void Reset(const char* reason) {
    const bool wasArmed = g_armed.exchange(false, std::memory_order_acq_rel);
    const uint64_t start = g_catchStartMs.exchange(0, std::memory_order_relaxed);
    const bool eventSent = g_eventSent.exchange(false, std::memory_order_relaxed);
    g_catchLogged.store(false, std::memory_order_relaxed);
    g_eventInvalidLogged.store(false, std::memory_order_relaxed);
    if (!wasArmed) return;

    const uint64_t now = NowMs();
    const uint64_t elapsed = (start != 0 && now >= start) ? (now - start) : 0;
    LogWrite(LogLevel::Info, "RESET: %s armedFor=%llums eventSent=%d", reason, static_cast<unsigned long long>(elapsed),
             eventSent ? 1 : 0);
}

void CheckWatchdog(const char* where) {
    if (!g_armed.load(std::memory_order_acquire)) return;
    const uint64_t start = g_catchStartMs.load(std::memory_order_acquire);
    if (start == 0) return;
    const uint64_t now = NowMs();
    if (now < start) return;
    const uint64_t elapsed = now - start;
    const uint32_t timeout = g_watchdogTimeoutMs.load(std::memory_order_relaxed);
    if (elapsed <= timeout) return;

    // Disarm this episode only: clearing the start stamp with a CAS proves the
    // episode we measured is still current, so a reset/arm cycle that raced
    // with us cannot have its fresh episode wiped.
    uint64_t expectedStart = start;
    if (!g_catchStartMs.compare_exchange_strong(expectedStart, 0, std::memory_order_acq_rel)) return;
    bool expectedArmed = true;
    if (!g_armed.compare_exchange_strong(expectedArmed, false, std::memory_order_acq_rel)) return;

    g_eventSent.store(false, std::memory_order_relaxed);
    g_catchLogged.store(false, std::memory_order_relaxed);
    g_eventInvalidLogged.store(false, std::memory_order_relaxed);
    LogWrite(LogLevel::Warn, "WATCHDOG: armed for %llums (> %ums) at %s; auto-reset",
             static_cast<unsigned long long>(elapsed), timeout, where);
}

bool TryBeginEventSend() {
    bool expected = false;
    return g_eventSending.compare_exchange_strong(expected, true, std::memory_order_acq_rel);
}

void EndEventSend() {
    g_eventSending.store(false, std::memory_order_release);
}

bool TryClaimCatchLog() {
    bool expected = false;
    return g_catchLogged.compare_exchange_strong(expected, true, std::memory_order_acq_rel);
}

bool TryClaimEventInvalidLog() {
    bool expected = false;
    return g_eventInvalidLogged.compare_exchange_strong(expected, true, std::memory_order_acq_rel);
}

void MarkEventSent() {
    g_eventSent.store(true, std::memory_order_release);
}

}  // namespace state
}  // namespace af
