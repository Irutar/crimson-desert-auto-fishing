// MinHook installation for the fishing state machine hooks.
#pragma once

namespace af {

// Initializes MinHook, creates and enables all core hooks. On any failure
// removes everything it created and uninitializes MinHook (fail closed).
// Requires g_gameBase to be set and the version guard to have passed.
bool InstallFishingHooks();

}  // namespace af
