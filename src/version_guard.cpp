#include "version_guard.h"

#include <windows.h>
#include <bcrypt.h>

#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <vector>

#include "common.h"
#include "logger.h"
#include "memory.h"
#include "text.h"

#pragma comment(lib, "bcrypt.lib")

namespace af {
namespace {

constexpr DWORD kSha256Length = 32;
constexpr size_t kHashChunkSize = 1u << 20;  // 1 MiB

#ifdef AF_DIAGNOSTICS
bool Refuse(const std::string& detail) {
    LogWrite(LogLevel::Error, "REFUSED: executable profile mismatch: %s", detail.c_str());
    return false;
}
#define AF_REFUSE(...) Refuse(Format(__VA_ARGS__))
#else
// Consumer build: the refusal is silent (fail closed, hooks not installed) and
// no diagnostic detail strings are formatted.
bool Refuse() {
    return false;
}
#define AF_REFUSE(...) Refuse()
#endif

std::string Format(const char* fmt, ...) {
    char buffer[1024];
    va_list args;
    va_start(args, fmt);
    _vsnprintf_s(buffer, sizeof(buffer), _TRUNCATE, fmt, args);
    va_end(args);
    return std::string(buffer);
}

std::string HexBytes(const uint8_t* data, size_t size) {
    static const char kHexDigits[] = "0123456789ABCDEF";
    std::string out(size * 2, '\0');
    for (size_t i = 0; i < size; ++i) {
        out[i * 2] = kHexDigits[(data[i] >> 4) & 0x0F];
        out[i * 2 + 1] = kHexDigits[data[i] & 0x0F];
    }
    return out;
}

bool VerifyMappedHeaders(uintptr_t base, std::string& error) {
    if (!IsReadableRange(reinterpret_cast<const void*>(base), sizeof(IMAGE_DOS_HEADER))) {
        error = Format("module base 0x%llX is not readable", static_cast<unsigned long long>(base));
        return false;
    }
    const auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) {
        error = Format("bad DOS signature 0x%04X", static_cast<unsigned>(dos->e_magic));
        return false;
    }
    if (dos->e_lfanew < static_cast<LONG>(sizeof(IMAGE_DOS_HEADER)) || dos->e_lfanew > 0x10000) {
        error = Format("invalid e_lfanew 0x%lX", static_cast<unsigned long>(dos->e_lfanew));
        return false;
    }

    const uintptr_t ntAddress = base + static_cast<uintptr_t>(dos->e_lfanew);
    if (!IsReadableRange(reinterpret_cast<const void*>(ntAddress), sizeof(IMAGE_NT_HEADERS64))) {
        error = "NT headers are not readable";
        return false;
    }
    const auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(ntAddress);
    if (nt->Signature != IMAGE_NT_SIGNATURE) {
        error = Format("bad NT signature 0x%08X", static_cast<unsigned>(nt->Signature));
        return false;
    }
    if (nt->FileHeader.Machine != IMAGE_FILE_MACHINE_AMD64) {
        error = Format("machine 0x%04X != AMD64", static_cast<unsigned>(nt->FileHeader.Machine));
        return false;
    }
    if (nt->OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR64_MAGIC) {
        error = Format("optional header magic 0x%04X != PE32+", static_cast<unsigned>(nt->OptionalHeader.Magic));
        return false;
    }
    if (nt->OptionalHeader.ImageBase != profile::kImageBase) {
        error = Format("PE ImageBase 0x%llX != expected 0x%llX",
                       static_cast<unsigned long long>(nt->OptionalHeader.ImageBase),
                       static_cast<unsigned long long>(profile::kImageBase));
        return false;
    }
    if (nt->FileHeader.TimeDateStamp != profile::kTimeDateStamp) {
        error = Format("PE TimeDateStamp 0x%08X != expected 0x%08X",
                       static_cast<unsigned>(nt->FileHeader.TimeDateStamp), profile::kTimeDateStamp);
        return false;
    }
    if (nt->OptionalHeader.SizeOfImage != profile::kSizeOfImage) {
        error = Format("PE SizeOfImage 0x%X != expected 0x%X", static_cast<unsigned>(nt->OptionalHeader.SizeOfImage),
                       profile::kSizeOfImage);
        return false;
    }
    return true;
}

bool ComputeFileSha256(const std::wstring& path, uint64_t expectedSize, char outHex[65], std::string& error) {
    error.clear();
    HANDLE file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                              nullptr, OPEN_EXISTING, FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
    if (file == INVALID_HANDLE_VALUE) {
        error = Format("cannot open executable (win32 error %lu)", GetLastError());
        return false;
    }

    LARGE_INTEGER fileSize{};
    if (!GetFileSizeEx(file, &fileSize)) {
        error = Format("GetFileSizeEx failed (win32 error %lu)", GetLastError());
        CloseHandle(file);
        return false;
    }
    if (static_cast<uint64_t>(fileSize.QuadPart) != expectedSize) {
        error = Format("file size %llu != expected %llu", static_cast<unsigned long long>(fileSize.QuadPart),
                       static_cast<unsigned long long>(expectedSize));
        CloseHandle(file);
        return false;
    }

    BCRYPT_ALG_HANDLE algorithm = nullptr;
    BCRYPT_HASH_HANDLE hash = nullptr;
    std::vector<uint8_t> hashObject;
    std::vector<uint8_t> buffer(kHashChunkSize);
    bool ok = false;

    do {
        NTSTATUS status = BCryptOpenAlgorithmProvider(&algorithm, BCRYPT_SHA256_ALGORITHM, nullptr, 0);
        if (status < 0) {
            error = Format("BCryptOpenAlgorithmProvider failed (NTSTATUS 0x%08X)", static_cast<unsigned>(status));
            break;
        }

        DWORD hashLength = 0;
        DWORD propertySize = 0;
        status = BCryptGetProperty(algorithm, BCRYPT_HASH_LENGTH, reinterpret_cast<PUCHAR>(&hashLength),
                                   sizeof(hashLength), &propertySize, 0);
        if (status < 0 || hashLength != kSha256Length) {
            error = Format("unexpected SHA-256 hash length %lu (NTSTATUS 0x%08X)", hashLength,
                           static_cast<unsigned>(status));
            break;
        }

        DWORD objectLength = 0;
        status = BCryptGetProperty(algorithm, BCRYPT_OBJECT_LENGTH, reinterpret_cast<PUCHAR>(&objectLength),
                                   sizeof(objectLength), &propertySize, 0);
        if (status < 0 || objectLength == 0) {
            error = Format("BCryptGetProperty(OBJECT_LENGTH) failed (NTSTATUS 0x%08X)", static_cast<unsigned>(status));
            break;
        }

        hashObject.resize(objectLength);
        status = BCryptCreateHash(algorithm, &hash, hashObject.data(), objectLength, nullptr, 0, 0);
        if (status < 0) {
            error = Format("BCryptCreateHash failed (NTSTATUS 0x%08X)", static_cast<unsigned>(status));
            break;
        }

        uint64_t totalRead = 0;
        for (;;) {
            DWORD read = 0;
            if (!ReadFile(file, buffer.data(), static_cast<DWORD>(buffer.size()), &read, nullptr)) {
                error = Format("ReadFile failed (win32 error %lu)", GetLastError());
                break;
            }
            if (read == 0) break;
            totalRead += read;
            status = BCryptHashData(hash, buffer.data(), read, 0);
            if (status < 0) {
                error = Format("BCryptHashData failed (NTSTATUS 0x%08X)", static_cast<unsigned>(status));
                break;
            }
        }
        if (!error.empty()) break;

        if (totalRead != expectedSize) {
            error = Format("read %llu bytes, expected %llu", static_cast<unsigned long long>(totalRead),
                           static_cast<unsigned long long>(expectedSize));
            break;
        }

        uint8_t digest[kSha256Length]{};
        status = BCryptFinishHash(hash, digest, static_cast<ULONG>(sizeof(digest)), 0);
        if (status < 0) {
            error = Format("BCryptFinishHash failed (NTSTATUS 0x%08X)", static_cast<unsigned>(status));
            break;
        }

        const std::string hex = HexBytes(digest, sizeof(digest));
        std::memcpy(outHex, hex.c_str(), 65);
        ok = true;
    } while (false);

    if (hash != nullptr) BCryptDestroyHash(hash);
    if (algorithm != nullptr) BCryptCloseAlgorithmProvider(algorithm, 0);
    CloseHandle(file);
    return ok;
}

bool VerifyPrologues(uintptr_t base, std::string& error) {
#ifdef AF_DIAGNOSTICS
    size_t verified = 0;
#endif
    for (size_t i = 0; i < kVerifiedTargetCount; ++i) {
        const VerifiedTarget& target = kVerifiedTargets[i];
        if (!IsGameExecutableRange(base, profile::kSizeOfImage, target.rva, kPrologueSize)) {
            error = Format("%s @ RVA 0x%X is not committed executable image memory", target.name, target.rva);
            return false;
        }
        const auto* actual = reinterpret_cast<const uint8_t*>(base + target.rva);
        if (std::memcmp(actual, target.prologue, kPrologueSize) != 0) {
            const std::string actualHex = HexBytes(actual, kPrologueSize);
            const std::string expectedHex = HexBytes(target.prologue, kPrologueSize);
            error = Format("%s @ RVA 0x%X prologue mismatch: expected %s, got %s", target.name, target.rva,
                           expectedHex.c_str(), actualHex.c_str());
            return false;
        }
#ifdef AF_DIAGNOSTICS
        ++verified;
#endif
    }
#ifdef AF_DIAGNOSTICS
    LogWrite(LogLevel::Info, "VERSION_GUARD: prologues verified %zu/%zu", verified, kVerifiedTargetCount);
#endif
    return true;
}

}  // namespace

bool VerifyGameProfile(const std::wstring& exePath, uintptr_t gameBase) {
#ifdef AF_DIAGNOSTICS
    const std::string exeUtf8 = WideToUtf8(exePath.c_str());
    LogWrite(LogLevel::Info, "VERSION_GUARD: checking executable %s", exeUtf8.c_str());
#endif

    if (gameBase == 0) return AF_REFUSE("main module base is null");
    if (gameBase != profile::kImageBase) {
        return AF_REFUSE("main module loaded at 0x%llX, expected fixed base 0x%llX",
                         static_cast<unsigned long long>(gameBase),
                         static_cast<unsigned long long>(profile::kImageBase));
    }

    std::string error;
    if (!VerifyMappedHeaders(gameBase, error)) return AF_REFUSE("%s", error.c_str());

    char sha256Hex[65]{};
    if (!ComputeFileSha256(exePath, profile::kExeSize, sha256Hex, error)) return AF_REFUSE("%s", error.c_str());
    if (_stricmp(sha256Hex, profile::kSha256) != 0) {
        return AF_REFUSE("SHA-256 %s != expected %s (file size %llu)", sha256Hex, profile::kSha256,
                         static_cast<unsigned long long>(profile::kExeSize));
    }
    LogWrite(LogLevel::Info, "VERSION_GUARD: file size %llu and SHA-256 match",
             static_cast<unsigned long long>(profile::kExeSize));

    if (!VerifyPrologues(gameBase, error)) return AF_REFUSE("%s", error.c_str());

    LogWrite(LogLevel::Info,
             "VERSION_GUARD: PASS exe=%s size=%llu sha256=%s timestamp=0x%08X sizeofimage=0x%X prologues=%zu/%zu",
             exeUtf8.c_str(), static_cast<unsigned long long>(profile::kExeSize), sha256Hex, profile::kTimeDateStamp,
             profile::kSizeOfImage, kVerifiedTargetCount, kVerifiedTargetCount);
    return true;
}

}  // namespace af
