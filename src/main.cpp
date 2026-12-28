// Crimson Desert Auto-Fishing - ASI entry points and initialization worker.
//
// Loaded either by an ASI loader that calls the exported InitializeASI(),
// or by any loader that only triggers DllMain (PROCESS_ATTACH). Both paths
// funnel into a single worker thread started exactly once.
#include <windows.h>

#include <process.h>

#include <atomic>
#include <string>

#include "common.h"
#include "config.h"
#include "hooks.h"
#include "logger.h"
#include "state.h"
#include "text.h"
#include "version_guard.h"

namespace af {
namespace {

std::atomic<HMODULE> g_selfModule{nullptr};
std::atomic<bool> g_workerStarted{false};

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

bool GetModulePath(HMODULE module, std::wstring& out) {
    wchar_t path[32768];
    const DWORD length = GetModuleFileNameW(module, path, static_cast<DWORD>(sizeof(path) / sizeof(path[0])));
    if (length == 0 || length >= (sizeof(path) / sizeof(path[0]))) return false;
    out.assign(path, length);
    return true;
}

unsigned __stdcall WorkerMain(void*) {
    // Let the loader finish DllMain before touching the game image or MinHook.
    Sleep(200);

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

    std::wstring exePath;
    if (!GetModulePath(nullptr, exePath)) {
        LogWrite(LogLevel::Error,
                 "REFUSED: executable profile mismatch: GetModuleFileNameW(NULL) failed (win32 error %lu)",
                 GetLastError());
        return 0;
    }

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

    HMODULE game = GetModuleHandleW(nullptr);
    if (game == nullptr) {
        LogWrite(LogLevel::Error, "REFUSED: executable profile mismatch: main module handle unavailable");
        return 0;
    }
    const uintptr_t gameBase = reinterpret_cast<uintptr_t>(game);
    g_gameBase.store(gameBase, std::memory_order_release);

    if (!VerifyGameProfile(exePath, gameBase)) {
        LogWrite(LogLevel::Error, "INIT: version guard refused this executable; no hooks installed");
        return 0;
    }

    if (!InstallFishingHooks()) {
        LogWrite(LogLevel::Error, "INIT: hook installation failed; mod inactive");
        return 0;
    }

    LogWrite(LogLevel::Info, "READY: %s v%s active (CatchDelayMs=%u, WatchdogTimeoutMs=%u)", kModName, kModVersion,
             config.catchDelayMs, config.watchdogTimeoutMs);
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
using af::g_selfModule;

extern "C" BOOL WINAPI DllMain(HINSTANCE hinstDLL, DWORD fdwReason, LPVOID lpvReserved) {
    (void)lpvReserved;
    if (fdwReason == DLL_PROCESS_ATTACH) {
        g_selfModule.store(hinstDLL, std::memory_order_release);
        DisableThreadLibraryCalls(hinstDLL);
        EnsureWorkerStarted();
    }
    return TRUE;
}

extern "C" __declspec(dllexport) void InitializeASI() {
    EnsureWorkerStarted();
}
