// Fishing catch state machine (armed / catch timer / event-sent flags).
#pragma once

#include <cstdint>

namespace af {
namespace state {

// Set once by the worker thread before any hook is enabled.
void Configure(uint32_t catchDelayMs, uint32_t watchdogTimeoutMs, bool logCatch);
bool ShouldLogCatch();

bool IsArmed();
bool IsEventSent();
uint64_t ElapsedMs();

// True when armed and at least CatchDelayMs has elapsed since arming. When
// true and elapsedMsOut is non-null, receives the elapsed time.
bool IsForceReady(uint64_t* elapsedMsOut);

// Arms only on the disarmed -> armed transition (returns true when newly
// armed). Repeated calls while already armed are ignored and never restart the
// catch timer or clear eventSent (CATCH_ING is a per-tick handler).
bool Arm(const char* reason, int p2Flag);
void Reset(const char* reason);
void CheckWatchdog(const char* where);

// Event-send sequencing: TryBeginEventSend claims the single in-flight send
// slot; EndEventSend releases it (always call after a successful claim).
bool TryBeginEventSend();
void EndEventSend();

// One-shot per-catch log claims (reset on Arm/Reset). TryClaimCatchLog returns
// true once per catch so at most one CATCH line is logged at INFO level.
bool TryClaimCatchLog();
bool TryClaimEventInvalidLog();
void MarkEventSent();

}  // namespace state
}  // namespace af
