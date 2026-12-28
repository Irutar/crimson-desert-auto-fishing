#include "config.h"

#include <windows.h>

#include <cerrno>
#include <cstdlib>
#include <cstring>
#include <vector>

#include "logger.h"
#include "text.h"

namespace af {
namespace {

constexpr size_t kMaxIniBytes = 64 * 1024;
constexpr wchar_t kIniFileName[] = L"CrimsonDesertAutoFishing.ini";

const char kDefaultIni[] =
    "; Crimson Desert Auto-Fishing v2.07.03 - DIAGNOSTICS/TEST BUILD ONLY configuration\r\n"
    "; Not used by the consumer release build: the consumer ASI is zero-config and\r\n"
    "; zero-log (no INI is shipped, read, or created; logging is compiled out).\r\n"
    "; Used by the diagnostics build (dist\\diagnostics\\CrimsonDesertAutoFishing.asi),\r\n"
    "; which creates this file automatically when missing. Restart the game after editing.\r\n"
    ";\r\n"
    "; Enabled=1               Master switch (0 = mod inactive, no hooks installed)\r\n"
    "; SkipStruggle=1          Skip the fishing reel/struggle minigame after a manual hook\r\n"
    "; CatchDelayMs=350        Delay after the fish is hooked before forcing the catch (0-5000 ms)\r\n"
    "; WatchdogTimeoutMs=15000 Auto-reset the armed state if no catch completes (1000-120000 ms)\r\n"
    "; LogCatch=1              Log one line per catch (event send / forced success)\r\n"
    "; VerboseLog=0            Extra diagnostic logging\r\n"
    "\r\n"
    "[AutoFishing]\r\n"
    "Enabled=1\r\n"
    "SkipStruggle=1\r\n"
    "CatchDelayMs=350\r\n"
    "WatchdogTimeoutMs=15000\r\n"
    "LogCatch=1\r\n"
    "VerboseLog=0\r\n";

bool IsSpace(char c) {
    return c == ' ' || c == '\t' || c == '\r' || c == '\n';
}

char* Trim(char* text) {
    while (*text != '\0' && IsSpace(*text)) ++text;
    size_t len = std::strlen(text);
    while (len > 0 && IsSpace(text[len - 1])) {
        text[--len] = '\0';
    }
    return text;
}

bool ParseInt(const char* text, long& out) {
    if (text == nullptr || *text == '\0') return false;
    errno = 0;
    char* end = nullptr;
    const long value = std::strtol(text, &end, 10);
    if (end == text || *end != '\0' || errno == ERANGE) return false;
    out = value;
    return true;
}

bool ParseBool(const char* text, bool& out) {
    if (_stricmp(text, "true") == 0 || _stricmp(text, "yes") == 0 || _stricmp(text, "on") == 0) {
        out = true;
        return true;
    }
    if (_stricmp(text, "false") == 0 || _stricmp(text, "no") == 0 || _stricmp(text, "off") == 0) {
        out = false;
        return true;
    }
    long value = 0;
    if (!ParseInt(text, value)) return false;
    out = (value != 0);
    return true;
}

void ApplyBoolKey(Config& cfg, const char* key, const char* value, bool Config::*member) {
    bool parsed = false;
    if (!ParseBool(value, parsed)) {
        LogWrite(LogLevel::Warn, "CONFIG: invalid value for %s ('%s'); using default", key, value);
        return;
    }
    cfg.*member = parsed;
}

void ApplyRangedKey(Config& cfg, const char* key, const char* value, uint32_t Config::*member, uint32_t minValue,
                    uint32_t maxValue) {
    long parsed = 0;
    if (!ParseInt(value, parsed)) {
        LogWrite(LogLevel::Warn, "CONFIG: invalid value for %s ('%s'); using default", key, value);
        return;
    }
    uint32_t clamped = 0;
    if (parsed < static_cast<long>(minValue)) {
        clamped = minValue;
    } else if (parsed > static_cast<long>(maxValue)) {
        clamped = maxValue;
    } else {
        clamped = static_cast<uint32_t>(parsed);
    }
    if (clamped != static_cast<uint32_t>(parsed)) {
        LogWrite(LogLevel::Warn, "CONFIG: %s=%ld out of range (%u..%u); clamped to %u", key, parsed, minValue,
                 maxValue, clamped);
    }
    cfg.*member = clamped;
}

void ParseIni(char* text, Config& cfg) {
    bool inAutoFishing = false;
    char* cursor = text;
    while (cursor != nullptr && *cursor != '\0') {
        char* line = cursor;
        char* newline = std::strchr(cursor, '\n');
        if (newline != nullptr) {
            *newline = '\0';
            cursor = newline + 1;
        } else {
            cursor = nullptr;
        }

        line = Trim(line);
        if (*line == '\0' || *line == ';' || *line == '#') continue;

        if (*line == '[') {
            char* close = std::strchr(line, ']');
            if (close != nullptr) *close = '\0';
            const char* section = Trim(line + 1);
            inAutoFishing = (_stricmp(section, "AutoFishing") == 0);
            continue;
        }
        if (!inAutoFishing) continue;

        char* equals = std::strchr(line, '=');
        if (equals == nullptr) continue;
        *equals = '\0';
        const char* key = Trim(line);
        char* value = Trim(equals + 1);
        if (*key == '\0') continue;

        for (char* c = value; *c != '\0'; ++c) {
            if (*c == ';' || *c == '#') {
                *c = '\0';
                break;
            }
        }
        value = Trim(value);
        if (*value == '\0') continue;

        if (_stricmp(key, "Enabled") == 0) {
            ApplyBoolKey(cfg, key, value, &Config::enabled);
        } else if (_stricmp(key, "SkipStruggle") == 0) {
            ApplyBoolKey(cfg, key, value, &Config::skipStruggle);
        } else if (_stricmp(key, "CatchDelayMs") == 0) {
            ApplyRangedKey(cfg, key, value, &Config::catchDelayMs, kMinCatchDelayMs, kMaxCatchDelayMs);
        } else if (_stricmp(key, "WatchdogTimeoutMs") == 0) {
            ApplyRangedKey(cfg, key, value, &Config::watchdogTimeoutMs, kMinWatchdogTimeoutMs,
                           kMaxWatchdogTimeoutMs);
        } else if (_stricmp(key, "LogCatch") == 0) {
            ApplyBoolKey(cfg, key, value, &Config::logCatch);
        } else if (_stricmp(key, "VerboseLog") == 0) {
            ApplyBoolKey(cfg, key, value, &Config::verboseLog);
        } else {
            LogWrite(LogLevel::Warn, "CONFIG: unknown key '%s' in [AutoFishing] ignored", key);
        }
    }
}

// Attempts to open and parse an existing INI file. Returns false and leaves
// GetLastError() set when the file could not be opened.
bool TryReadIni(const std::wstring& path, Config& out) {
    HANDLE file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                              nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return false;

    std::vector<char> buffer(kMaxIniBytes + 1, '\0');
    DWORD total = 0;
    while (total < kMaxIniBytes) {
        DWORD got = 0;
        if (!ReadFile(file, buffer.data() + total, static_cast<DWORD>(kMaxIniBytes - total), &got, nullptr)) break;
        if (got == 0) break;
        total += got;
    }
    CloseHandle(file);
    buffer[total] = '\0';

    char* text = buffer.data();
    if (total >= 3 && static_cast<unsigned char>(text[0]) == 0xEF && static_cast<unsigned char>(text[1]) == 0xBB &&
        static_cast<unsigned char>(text[2]) == 0xBF) {
        text += 3;
    }
    ParseIni(text, out);
    return true;
}

}  // namespace

const char* ConfigSourceName(ConfigSource source) {
    switch (source) {
        case ConfigSource::File:
            return "file";
        case ConfigSource::CreatedDefault:
            return "created_default";
        case ConfigSource::FallbackDefault:
            return "builtin_default";
    }
    return "unknown";
}

bool LoadOrCreateConfig(const std::wstring& path, Config& out, ConfigSource& source) {
    out = Config{};

    if (TryReadIni(path, out)) {
        source = ConfigSource::File;
        return true;
    }
    const DWORD openError = GetLastError();
    if (openError != ERROR_FILE_NOT_FOUND && openError != ERROR_PATH_NOT_FOUND) {
        LogWrite(LogLevel::Warn, "CONFIG: cannot read %s (win32 error %lu); using built-in defaults",
                 WideToUtf8(path.c_str()).c_str(), openError);
        source = ConfigSource::FallbackDefault;
        return false;
    }

    HANDLE file = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file != INVALID_HANDLE_VALUE) {
        const DWORD length = static_cast<DWORD>(std::strlen(kDefaultIni));
        DWORD written = 0;
        const BOOL writeOk = WriteFile(file, kDefaultIni, length, &written, nullptr);
        CloseHandle(file);
        if (writeOk && written == length) {
            LogWrite(LogLevel::Info, "CONFIG: %s missing; created default configuration file",
                     WideToUtf8(kIniFileName).c_str());
            out = Config{};
            source = ConfigSource::CreatedDefault;
            return true;
        }
        LogWrite(LogLevel::Warn, "CONFIG: failed to write default configuration file (win32 error %lu); using built-in defaults",
                 GetLastError());
        out = Config{};
        source = ConfigSource::FallbackDefault;
        return false;
    }

    const DWORD createError = GetLastError();
    if (createError == ERROR_FILE_EXISTS) {
        if (TryReadIni(path, out)) {
            source = ConfigSource::File;
            return true;
        }
    }
    LogWrite(LogLevel::Warn, "CONFIG: cannot create %s (win32 error %lu); using built-in defaults",
             WideToUtf8(path.c_str()).c_str(), createError);
    out = Config{};
    source = ConfigSource::FallbackDefault;
    return false;
}

}  // namespace af
