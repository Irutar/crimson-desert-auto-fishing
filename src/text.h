// Small text conversion helpers.
#pragma once

#include <windows.h>

#include <string>

namespace af {

inline std::string WideToUtf8(const wchar_t* text) {
    if (text == nullptr || *text == L'\0') return std::string();
    const int len = WideCharToMultiByte(CP_UTF8, 0, text, -1, nullptr, 0, nullptr, nullptr);
    if (len <= 1) return std::string();
    std::string out(static_cast<size_t>(len - 1), '\0');
    WideCharToMultiByte(CP_UTF8, 0, text, -1, out.data(), len, nullptr, nullptr);
    return out;
}

}  // namespace af
