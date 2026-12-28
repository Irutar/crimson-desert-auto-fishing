// Executable profile verification (fail closed before installing any hook).
#pragma once

#include <string>

namespace af {

// Verifies the running executable against the supported profile:
//   - loaded module base equals the fixed preferred ImageBase
//   - mapped PE headers: AMD64, ImageBase, TimeDateStamp, SizeOfImage
//   - on-disk file size and SHA-256
//   - all verified target RVAs are executable image memory with matching
//     16-byte prologues
// On failure logs "REFUSED: executable profile mismatch (...)" and returns false.
// On success logs a VERSION_GUARD: PASS line and returns true.
bool VerifyGameProfile(const std::wstring& exePath, uintptr_t gameBase);

}  // namespace af
