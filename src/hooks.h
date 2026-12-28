// MinHook installation for the fishing state machine hooks.
#pragma once

namespace af {

// Initializes MinHook, creates and enables all core hooks. A failed attempt
// is rolled back completely (never leaves a partial hook set behind) and is
// retried a bounded number of times with backoff, which absorbs transient
// failures while other ASI mods hook the process at startup. After enabling,
// the patched targets are read back to confirm the detours are live.
// Requires g_gameBase to be set and the version guard to have passed.
bool InstallFishingHooks();

}  // namespace af
