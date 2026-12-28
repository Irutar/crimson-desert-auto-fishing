// Crimson Desert Auto-Fishing - shared constants and verified build profile.
// Clean-room reimplementation for Crimson Desert 2.07.03 / EXE 1.0.0.4090.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>

namespace af {

constexpr const char* kModName = "CrimsonDesertAutoFishing";
constexpr const char* kModVersion = "2.07.03";  // matches the supported game build (Crimson Desert 2.07.03)

// Supported executable profile (Crimson Desert build 2.07.03, EXE 1.0.0.4090).
namespace profile {
constexpr uint64_t kExeSize = 326183832ULL;
constexpr uint32_t kTimeDateStamp = 0x6B2386B5u;
constexpr uint32_t kSizeOfImage = 0x13C1F000u;
constexpr uintptr_t kImageBase = 0x140000000ULL;
constexpr const char* kSha256 = "0B51531CCD56E3699C6AEE3101171CA3379A506ED5857308C35D35FB7859FE1E";
}  // namespace profile

// RVAs (relative to the main module base, ImageBase 0x140000000) verified for
// the supported executable profile. Also mirrored in tools/check_build_compat.py.
namespace rva {
constexpr uint32_t kCheckSuccess = 0x14C1C00;  // uint8_t __fastcall(int64_t)
constexpr uint32_t kHookSet = 0x14C68D0;       // state handler
constexpr uint32_t kCatchIng = 0x14C69E0;      // state handler
constexpr uint32_t kGetStart = 0x14C6C80;      // state handler
constexpr uint32_t kControlWait = 0x14C6640;   // state handler
constexpr uint32_t kCancel = 0x14C70E0;        // state handler
constexpr uint32_t kCasting = 0x14C5EA0;       // state handler
constexpr uint32_t kLureWait = 0x14C6610;      // state handler
constexpr uint32_t kDefault = 0x14C5350;       // state handler
constexpr uint32_t kGetStart2 = 0x14C6EC0;     // state handler
constexpr uint32_t kBigGetStart2 = 0x14C6F10;  // state handler
constexpr uint32_t kLureWaitNpc = 0x14C6670;   // state handler (optional reset)
constexpr uint32_t kReelTick1 = 0x14C48A0;     // void __fastcall(p1, p2, p3, p4)
constexpr uint32_t kPullCheck = 0x14C3600;     // void __fastcall(p1, p2, p3, float)
constexpr uint32_t kGetResult = 0x14C7A90;     // uint8_t __fastcall(p1, p2)
constexpr uint32_t kSendEvent = 0x958CBE0;     // void* __fastcall(target, senderSlot, buf, flags)
constexpr uint32_t kInitEvent = 0x1A17720;     // void __fastcall(outBuf, desc)

// Data globals (not hooked; read at runtime).
constexpr uint32_t kEventId = 0x6ED980C;
constexpr uint32_t kEventValueBits = 0x6ED9810;
constexpr uint32_t kReelPressActionId = 0x7011574;
constexpr uint32_t kReelRollActionId = 0x70114C8;
}  // namespace rva

constexpr uint32_t kFallbackReelPressActionId = 0x04EAD8FCu;  // hash("FishingReelPress")
constexpr uint32_t kFallbackReelRollActionId = 0xD93D10D6u;   // hash("FishingReelRoll")
constexpr uint32_t kMaxEventId = 0x225;                        // 550 events
constexpr uint32_t kInputVtableSlotOffset = 0x40;              // IsInputActive vtable slot
constexpr size_t kPrologueSize = 16;

struct VerifiedTarget {
    const char* name;
    uint32_t rva;
    uint8_t prologue[kPrologueSize];
};

// All RVAs whose 16-byte prologue is verified at startup before any hook is
// installed (fail closed on any mismatch).
extern const VerifiedTarget kVerifiedTargets[];
extern const size_t kVerifiedTargetCount;

// Main executable base address, stored once by the worker thread before the
// version guard runs and before any hook is enabled. Detours read it through
// GameBase() (acquire load).
extern std::atomic<uintptr_t> g_gameBase;

inline uintptr_t GameBase() {
    return g_gameBase.load(std::memory_order_acquire);
}

}  // namespace af
