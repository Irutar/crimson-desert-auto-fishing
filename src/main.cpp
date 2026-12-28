// Crimson Desert Auto-Fishing - ASI entry points and initialization worker.
//
// Loaded either by an ASI loader that calls the exported InitializeASI(),
// or by any loader that only triggers DllMain (PROCESS_ATTACH). Both paths
// funnel into a single worker thread started exactly once.
//
// Build profiles (selected at compile time):
//   - Consumer release (default): zero-config, zero-log. Only the main EXE
//     path is resolved (for the read-only version guard); no log/INI path is
//     constructed, no file is opened or created, and logging calls compile to
//     no-ops. Catch delay (350 ms) and watchdog (15000 ms) are fixed constants.
//   - Diagnostics (/DAF_DIAGNOSTICS): loads CrimsonDesertAutoFishing.ini next
//     to the ASI (creating it with defaults when missing) and logs to
//     CrimsonDesertAutoFishing.log.
#include <windows.h>

#include <process.h>

#include <atomic>
#include <string>

#include "common.h"
#ifdef AF_DIAGNOSTICS
#include "config.h"
#endif
#include "hooks.h"
#include "logger.h"
#ifdef AF_DIAGNOSTICS
#include "state.h"
#include "text.h"
#endif
#include "version_guard.h"

namespace af {
namespace {

std::atomic<bool> g_workerStarted{false};

#ifdef AF_DIAGNOSTICS
std::atomic<HMODULE> g_selfModule{nullptr};

std::wstring ParentDirectory(const std::wstring& path) {
    const size_t pos = path.find_last_of(L"\\/");
    if (pos == std::wstring::npos) return std::wstring();
    return path.substr(0, pos);
}

std::wstring JoinPath(const std::wstring& directory, const wchar_t* fileName) {
    if (directory.empty()) return std::wstring(fileName);
    const wchar_t last = directory.back();
    if (last == L'\\' || last == L'/') return directory + fileName;
    return directory + L"\\" + fileName;
}
#endif  // AF_DIAGNOSTICS

bool GetModulePath(HMODULE module, std::wstring& out) {
    wchar_t path[32768];
    const DWORD length = GetModuleFileNameW(module, path, static_cast<DWORD>(sizeof(path) / sizeof(path[0])));
    if (length == 0 || length >= (sizeof(path) / sizeof(path[0]))) return false;
    out.assign(path, length);
    return true;
}

// A transient read failure of the game executable during launch (for example
// a signature/AV scan holding the file) must not silently disable the mod, so
// the read-only guard is retried a bounded number of times. Hooks are only
// ever installed after a complete guard pass (fail closed).
constexpr int kGuardMaxAttempts = 3;
constexpr DWORD kGuardRetryDelayMs = 400;

unsigned __stdcall WorkerMain(void*) {
    // Let the loader finish DllMain before touching the game image or MinHook.
    Sleep(200);

#ifdef AF_DIAGNOSTICS
    HMODULE self = g_selfModule.load(std::memory_order_acquire);
    if (self == nullptr) {
        HMODULE found = nullptr;
        if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                               reinterpret_cast<LPCWSTR>(&WorkerMain), &found) != 0) {
            self = found;
        }
    }

    std::wstring selfPath;
    if (!GetModulePath(self, selfPath)) return 0;

    const std::wstring moduleDir = ParentDirectory(selfPath);
    const std::wstring logPath = JoinPath(moduleDir, L"CrimsonDesertAutoFishing.log");
    const std::wstring iniPath = JoinPath(moduleDir, L"CrimsonDesertAutoFishing.ini");

    LogInit(logPath.c_str());
    LogWrite(LogLevel::Info, "==== %s v%s starting (pid=%lu) ====", kModName, kModVersion, GetCurrentProcessId());
    LogWrite(LogLevel::Info, "INIT: module=%s", WideToUtf8(selfPath.c_str()).c_str());
    LogWrite(LogLevel::Info, "INIT: config=%s log=%s", WideToUtf8(iniPath.c_str()).c_str(),
             WideToUtf8(logPath.c_str()).c_str());
#endif  // AF_DIAGNOSTICS

    std::wstring exePath;
    if (!GetModulePath(nullptr, exePath)) {
        LogWrite(LogLevel::Error,
                 "REFUSED: executable profile mismatch: GetModuleFileNameW(NULL) failed (win32 error %lu)",
                 GetLastError());
        return 0;
    }

#ifdef AF_DIAGNOSTICS
    Config config;
    ConfigSource source = ConfigSource::FallbackDefault;
    LoadOrCreateConfig(iniPath, config, source);
    LogSetVerbose(config.verboseLog);
    state::Configure(config.catchDelayMs, config.watchdogTimeoutMs, config.logCatch);
    LogWrite(LogLevel::Info,
             "CONFIG: source=%s Enabled=%d SkipStruggle=%d CatchDelayMs=%u WatchdogTimeoutMs=%u LogCatch=%d "
             "VerboseLog=%d",
             ConfigSourceName(source), config.enabled ? 1 : 0, config.skipStruggle ? 1 : 0, config.catchDelayMs,
             config.watchdogTimeoutMs, config.logCatch ? 1 : 0, config.verboseLog ? 1 : 0);

    if (!config.enabled) {
        LogWrite(LogLevel::Info, "INIT: disabled by configuration (Enabled=0); no hooks installed");
        return 0;
    }
    if (!config.skipStruggle) {
        LogWrite(LogLevel::Info, "INIT: disabled by configuration (SkipStruggle=0); no hooks installed");
        return 0;
    }
#endif  // AF_DIAGNOSTICS

    HMODULE game = GetModuleHandleW(nullptr);
    if (game == nullptr) {
        LogWrite(LogLevel::Error, "REFUSED: executable profile mismatch: main module handle unavailable");
        return 0;
    }
    const uintptr_t gameBase = reinterpret_cast<uintptr_t>(game);
    g_gameBase.store(gameBase, std::memory_order_release);

    bool guardOk = false;
    for (int attempt = 1; attempt <= kGuardMaxAttempts; ++attempt) {
        guardOk = VerifyGameProfile(exePath, gameBase);
        if (guardOk) break;
        if (attempt < kGuardMaxAttempts) Sleep(kGuardRetryDelayMs);
    }
    if (!guardOk) {
        LogWrite(LogLevel::Error, "INIT: version guard refused this executable; no hooks installed");
        return 0;
    }

    if (!InstallFishingHooks()) {
        LogWrite(LogLevel::Error, "INIT: hook installation failed; mod inactive");
        return 0;
    }

#ifdef AF_DIAGNOSTICS
    LogWrite(LogLevel::Info, "READY: %s v%s active (CatchDelayMs=%u, WatchdogTimeoutMs=%u)", kModName, kModVersion,
             config.catchDelayMs, config.watchdogTimeoutMs);
#endif
    return 0;
}

void EnsureWorkerStarted() {
    bool expected = false;
    if (!g_workerStarted.compare_exchange_strong(expected, true, std::memory_order_acq_rel)) return;
    const uintptr_t handle = _beginthreadex(nullptr, 0, WorkerMain, nullptr, 0, nullptr);
    if (handle == 0) {
        g_workerStarted.store(false, std::memory_order_release);
        return;
    }
    CloseHandle(reinterpret_cast<HANDLE>(handle));
}

}  // namespace
}  // namespace af

using af::EnsureWorkerStarted;
#ifdef AF_DIAGNOSTICS
using af::g_selfModule;
#endif

extern "C" BOOL WINAPI DllMain(HINSTANCE hinstDLL, DWORD fdwReason, LPVOID lpvReserved) {
    (void)hinstDLL;
    (void)lpvReserved;
    if (fdwReason == DLL_PROCESS_ATTACH) {
#ifdef AF_DIAGNOSTICS
        g_selfModule.store(hinstDLL, std::memory_order_release);
#endif
        DisableThreadLibraryCalls(hinstDLL);
        EnsureWorkerStarted();
    }
    return TRUE;
}

extern "C" __declspec(dllexport) void InitializeASI() {
    EnsureWorkerStarted();
}
