// Fishing catch state machine (armed / catch timer / event-sent flags).
#pragma once

#include <cstdint>

namespace af {
namespace state {

// Fixed behavior constants used by the consumer build (zero-config). The
// diagnostics build may override them at startup from its INI file.
constexpr uint32_t kCatchDelayMsDefault = 350;
constexpr uint32_t kWatchdogTimeoutMsDefault = 15000;

// CATCH_ING ticks every frame (~13-15 ms at 60+ fps) while the catch minigame
// is active. Other state-handler calls interleaved by the game (observed:
// DEFAULT and LURE_WAIT_NPC at the camp spot where several fishing gimmicks
// tick) must not disarm the episode while CATCH_ING is live. A CATCH_ING tick
// within this window marks the catch as active; once CATCH_ING stops (quiet
// gap longer than this window), handler resets apply again.
constexpr uint32_t kCatchLiveWindowMs = 250;

#ifdef AF_DIAGNOSTICS
// Diagnostics-only: apply INI overrides and per-catch logging gates. The
// consumer build never calls these and compiles the logging out entirely.
void Configure(uint32_t catchDelayMs, uint32_t watchdogTimeoutMs, bool logCatch);
bool ShouldLogCatch();
bool TryClaimCatchLog();
bool TryClaimEventInvalidLog();
#endif

bool IsArmed();
bool IsEventSent();
uint64_t ElapsedMs();

// True when armed and at least CatchDelayMs has elapsed since arming. When
// true and elapsedMsOut is non-null, receives the elapsed time.
bool IsForceReady(uint64_t* elapsedMsOut);

// Records that CATCH_ING ran (called at the entry of the CATCH_ING detour on
// every invocation, any flag/p2). While CATCH_ING keeps ticking, handler
// resets are ignored (see ResetFromHandler).
void NoteCatchIngTick();

// Arms only on the disarmed -> armed transition (returns true when newly
// armed). Repeated calls while already armed are ignored and never restart the
// catch timer or clear eventSent (CATCH_ING is a per-tick handler).
bool Arm(const char* reason, int p2Flag);
// Unconditional reset (CATCH_ING flag==2, NATURAL_CATCH, watchdog).
void Reset(const char* reason);
// Reset for the other state-handler detours: ignored while armed and CATCH_ING
// ticked within kCatchLiveWindowMs (the game interleaves other handler ticks
// with an active catch), otherwise behaves like Reset.
void ResetFromHandler(const char* reason, void* p1, void* p2);
void CheckWatchdog(const char* where);

// Event-send sequencing: TryBeginEventSend claims the single in-flight send
// slot; EndEventSend releases it (always call after a successful claim).
bool TryBeginEventSend();
void EndEventSend();

void MarkEventSent();

}  // namespace state
}  // namespace af
