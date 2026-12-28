// Pointer validation helpers for reading/writing game memory safely.
#pragma once

#include <windows.h>

#include <cstdint>
#include <cstring>

namespace af {

constexpr uintptr_t kMinUserAddress = 0x10000ULL;
constexpr uintptr_t kMaxUserAddress = 0x00007FFFFFFEFFFFULL;

inline bool IsPlausibleUserPtr(uintptr_t p) {
    return p >= kMinUserAddress && p <= kMaxUserAddress;
}

inline bool IsPlausibleUserPtr(const void* p) {
    return IsPlausibleUserPtr(reinterpret_cast<uintptr_t>(p));
}

inline bool IsReadableRange(const void* addr, size_t size) {
    if (addr == nullptr || size == 0) return false;
    const uintptr_t start = reinterpret_cast<uintptr_t>(addr);
    if (!IsPlausibleUserPtr(start) || size > kMaxUserAddress - start) return false;

    MEMORY_BASIC_INFORMATION mbi{};
    if (VirtualQuery(addr, &mbi, sizeof(mbi)) == 0) return false;
    if (mbi.State != MEM_COMMIT) return false;
    if ((mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) != 0) return false;

    const uintptr_t regionEnd = reinterpret_cast<uintptr_t>(mbi.BaseAddress) + mbi.RegionSize;
    return start + size <= regionEnd;
}

inline bool IsWritableRange(const void* addr, size_t size) {
    if (addr == nullptr || size == 0) return false;
    const uintptr_t start = reinterpret_cast<uintptr_t>(addr);
    if (!IsPlausibleUserPtr(start) || size > kMaxUserAddress - start) return false;

    MEMORY_BASIC_INFORMATION mbi{};
    if (VirtualQuery(addr, &mbi, sizeof(mbi)) == 0) return false;
    if (mbi.State != MEM_COMMIT) return false;
    if ((mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) != 0) return false;

    const DWORD prot = mbi.Protect & 0xFF;
    const bool writable = (prot == PAGE_READWRITE) || (prot == PAGE_WRITECOPY) ||
                          (prot == PAGE_EXECUTE_READWRITE) || (prot == PAGE_EXECUTE_WRITECOPY);
    if (!writable) return false;

    const uintptr_t regionEnd = reinterpret_cast<uintptr_t>(mbi.BaseAddress) + mbi.RegionSize;
    return start + size <= regionEnd;
}

// True when [gameBase + rva, gameBase + rva + size) lies inside the main
// module image and is committed executable memory.
inline bool IsGameExecutableRange(uintptr_t gameBase, uint32_t imageSize, uint32_t rva, size_t size) {
    if (gameBase == 0 || size == 0) return false;
    if (rva > imageSize || size > static_cast<size_t>(imageSize - rva)) return false;

    const uintptr_t addr = gameBase + rva;
    MEMORY_BASIC_INFORMATION mbi{};
    if (VirtualQuery(reinterpret_cast<LPCVOID>(addr), &mbi, sizeof(mbi)) == 0) return false;
    if (mbi.State != MEM_COMMIT) return false;
    if ((mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) != 0) return false;

    const DWORD prot = mbi.Protect & 0xFF;
    const bool exec = (prot == PAGE_EXECUTE) || (prot == PAGE_EXECUTE_READ) ||
                      (prot == PAGE_EXECUTE_READWRITE) || (prot == PAGE_EXECUTE_WRITECOPY);
    if (!exec) return false;

    const uintptr_t regionEnd = reinterpret_cast<uintptr_t>(mbi.BaseAddress) + mbi.RegionSize;
    return addr + size <= regionEnd;
}

inline bool IsGameExecutableAddress(uintptr_t gameBase, uint32_t imageSize, uintptr_t addr) {
    if (gameBase == 0 || addr < gameBase) return false;
    const uintptr_t rva = addr - gameBase;
    if (rva >= imageSize) return false;
    return IsGameExecutableRange(gameBase, imageSize, static_cast<uint32_t>(rva), 1);
}

template <typename T>
inline bool SafeRead(const void* addr, T& out) {
    if (!IsReadableRange(addr, sizeof(T))) return false;
    std::memcpy(&out, addr, sizeof(T));
    return true;
}

template <typename T>
inline bool SafeWrite(void* addr, const T& value) {
    if (!IsWritableRange(addr, sizeof(T))) return false;
    std::memcpy(addr, &value, sizeof(T));
    return true;
}

}  // namespace af
