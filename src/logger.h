// Thread-safe append-only logger with optional rate limiting.
#pragma once

#include <cstdint>

namespace af {

enum class LogLevel : int { Debug = 0, Info = 1, Warn = 2, Error = 3 };

// Opens (creating if needed) the log file for appending. The handle stays open
// for the lifetime of the process so hook detours can log at any time.
void LogInit(const wchar_t* logPath);
void LogShutdown();
void LogSetVerbose(bool verbose);
bool LogIsVerbose();

void LogWrite(LogLevel level, const char* fmt, ...);

// Logs at most once per `intervalMs` for a given key (keys are short ASCII
// identifiers). Used to keep per-frame failures from flooding the log.
void LogWriteRateLimited(const char* key, uint64_t intervalMs, LogLevel level, const char* fmt, ...);

}  // namespace af
