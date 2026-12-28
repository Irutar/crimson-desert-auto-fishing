// Fishing catch state machine (armed / catch timer / event-sent flags).
#pragma once

#include <cstdint>

namespace af {
namespace state {

// Fixed behavior constants used by the consumer build (zero-config). The
// diagnostics build may override them at startup from its INI file.
constexpr uint32_t kCatchDelayMsDefault = 350;
constexpr uint32_t kWatchdogTimeoutMsDefault = 15000;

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

void MarkEventSent();

}  // namespace state
}  // namespace af
