// INI configuration (CrimsonDesertAutoFishing.ini, [AutoFishing] section).
#pragma once

#include <cstdint>
#include <string>

namespace af {

struct Config {
    bool enabled = true;
    bool skipStruggle = true;
    uint32_t catchDelayMs = 350;
    uint32_t watchdogTimeoutMs = 15000;
    bool logCatch = true;
    bool verboseLog = false;
};

constexpr uint32_t kMinCatchDelayMs = 0;
constexpr uint32_t kMaxCatchDelayMs = 5000;
constexpr uint32_t kMinWatchdogTimeoutMs = 1000;
constexpr uint32_t kMaxWatchdogTimeoutMs = 120000;

enum class ConfigSource {
    File,
    CreatedDefault,
    FallbackDefault,
};

const char* ConfigSourceName(ConfigSource source);

// Reads `path`, creating it with built-in defaults when missing. Never throws;
// on I/O failure falls back to built-in defaults. Invalid values fall back to
// their defaults with a warning; out-of-range values are clamped.
// Returns true when configuration came from a file (existing or newly created).
bool LoadOrCreateConfig(const std::wstring& path, Config& out, ConfigSource& source);

}  // namespace af
