// Diagnostics logging API.
//
// AF_DIAGNOSTICS builds link logger.cpp and write CrimsonDesertAutoFishing.log.
// The consumer release build defines nothing here beyond no-op macros: every
// logging call (and its arguments) is discarded by the preprocessor before any
// formatting, locking, or logging bookkeeping can happen, and logger.cpp is not
// compiled or linked at all.
#pragma once

#include <cstdint>

namespace af {

enum class LogLevel : int { Debug = 0, Info = 1, Warn = 2, Error = 3 };

}  // namespace af

#ifdef AF_DIAGNOSTICS

namespace af {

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

#else  // !AF_DIAGNOSTICS - consumer release profile: logging compiled out.

// Function-like macros drop the whole invocation, including all arguments, so
// no format strings, path strings, or argument evaluations survive into the
// consumer binary.
#define LogInit(...) ((void)0)
#define LogShutdown() ((void)0)
#define LogSetVerbose(...) ((void)0)
#define LogIsVerbose() (false)
#define LogWrite(...) ((void)0)
#define LogWriteRateLimited(...) ((void)0)

#endif  // AF_DIAGNOSTICS
