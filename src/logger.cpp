#include "logger.h"

#include <windows.h>

#include <atomic>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <mutex>

namespace af {
namespace {

constexpr size_t kMaxMessage = 1024;
constexpr size_t kMaxLine = 1400;
constexpr size_t kMaxRateKeys = 32;
constexpr size_t kMaxKeyLength = 32;

std::mutex g_logMutex;
HANDLE g_logFile = INVALID_HANDLE_VALUE;
std::atomic<bool> g_verbose{false};

struct RateLimitEntry {
    char key[kMaxKeyLength];
    uint64_t lastMs;
};

RateLimitEntry g_rateEntries[kMaxRateKeys]{};  // guarded by g_logMutex

const char* LevelTag(LogLevel level) {
    switch (level) {
        case LogLevel::Debug:
            return "DEBUG";
        case LogLevel::Info:
            return "INFO ";
        case LogLevel::Warn:
            return "WARN ";
        case LogLevel::Error:
            return "ERROR";
    }
    return "INFO ";
}

void WriteLineLocked(LogLevel level, const char* message) {
    if (g_logFile == INVALID_HANDLE_VALUE) return;

    SYSTEMTIME st{};
    GetLocalTime(&st);
    char line[kMaxLine];
    int n = _snprintf_s(line, sizeof(line), _TRUNCATE, "[%04u-%02u-%02u %02u:%02u:%02u.%03u] [%s] %s\r\n",
                        st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond, st.wMilliseconds,
                        LevelTag(level), message);
    if (n < 0) n = static_cast<int>(std::strlen(line));
    if (n <= 0) return;

    DWORD written = 0;
    WriteFile(g_logFile, line, static_cast<DWORD>(n), &written, nullptr);
    FlushFileBuffers(g_logFile);
}

void FormatMessage(char* out, size_t outSize, const char* fmt, va_list args) {
    _vsnprintf_s(out, outSize, _TRUNCATE, fmt, args);
}

void WriteLocked(LogLevel level, const char* message) {
    std::lock_guard<std::mutex> lock(g_logMutex);
    WriteLineLocked(level, message);
}

}  // namespace

void LogInit(const wchar_t* logPath) {
    std::lock_guard<std::mutex> lock(g_logMutex);
    if (g_logFile != INVALID_HANDLE_VALUE) {
        CloseHandle(g_logFile);
        g_logFile = INVALID_HANDLE_VALUE;
    }
    if (logPath == nullptr || logPath[0] == L'\0') return;
    g_logFile = CreateFileW(logPath, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                            nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
}

void LogShutdown() {
    std::lock_guard<std::mutex> lock(g_logMutex);
    if (g_logFile != INVALID_HANDLE_VALUE) {
        CloseHandle(g_logFile);
        g_logFile = INVALID_HANDLE_VALUE;
    }
}

void LogSetVerbose(bool verbose) {
    g_verbose.store(verbose, std::memory_order_relaxed);
}

bool LogIsVerbose() {
    return g_verbose.load(std::memory_order_relaxed);
}

void LogWrite(LogLevel level, const char* fmt, ...) {
    if (level == LogLevel::Debug && !g_verbose.load(std::memory_order_relaxed)) return;
    char message[kMaxMessage];
    va_list args;
    va_start(args, fmt);
    FormatMessage(message, sizeof(message), fmt, args);
    va_end(args);
    WriteLocked(level, message);
}

void LogWriteRateLimited(const char* key, uint64_t intervalMs, LogLevel level, const char* fmt, ...) {
    if (level == LogLevel::Debug && !g_verbose.load(std::memory_order_relaxed)) return;
    char message[kMaxMessage];
    va_list args;
    va_start(args, fmt);
    FormatMessage(message, sizeof(message), fmt, args);
    va_end(args);

    const uint64_t now = GetTickCount64();
    std::lock_guard<std::mutex> lock(g_logMutex);

    RateLimitEntry* entry = nullptr;
    RateLimitEntry* freeSlot = nullptr;
    size_t hash = 0;
    for (const char* p = key; *p != '\0'; ++p) hash = hash * 33u + static_cast<unsigned char>(*p);

    for (size_t i = 0; i < kMaxRateKeys; ++i) {
        if (std::strncmp(g_rateEntries[i].key, key, kMaxKeyLength) == 0) {
            entry = &g_rateEntries[i];
            break;
        }
        if (freeSlot == nullptr && g_rateEntries[i].key[0] == '\0') freeSlot = &g_rateEntries[i];
    }
    if (entry == nullptr) {
        entry = (freeSlot != nullptr) ? freeSlot : &g_rateEntries[hash % kMaxRateKeys];
        _snprintf_s(entry->key, sizeof(entry->key), _TRUNCATE, "%s", key);
        entry->lastMs = 0;
    }

    if (entry->lastMs != 0 && now >= entry->lastMs && (now - entry->lastMs) < intervalMs) return;
    entry->lastMs = (now == 0) ? 1 : now;
    WriteLineLocked(level, message);
}

}  // namespace af
