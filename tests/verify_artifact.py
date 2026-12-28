#!/usr/bin/env python3
"""Static artifact verifier for CrimsonDesertAutoFishing.asi.

Usage:
    python tests/verify_artifact.py [path\\to\\CrimsonDesertAutoFishing.asi]

Default path: dist\\CrimsonDesertAutoFishing.asi (relative to the repository root).
Exit code: 0 only if every check passes, 1 if any check fails, 2 if pefile is missing.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

try:
    import pefile
except ImportError:
    print("[FAIL] Python package 'pefile' is required (pip install pefile)")
    sys.exit(2)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ASI = REPO_ROOT / "dist" / "CrimsonDesertAutoFishing.asi"

EXPECTED_EXE_SHA256 = "0B51531CCD56E3699C6AEE3101171CA3379A506ED5857308C35D35FB7859FE1E"
# The 63-char suffix (without the leading zero) is the required byte fragment.
REQUIRED_SHA256_FRAGMENT = EXPECTED_EXE_SHA256[1:]

# (name, RVA, 16-byte prologue hex) - matches src/targets.cpp and
# tools/check_build_compat.py for Crimson Desert 2.07.03 / EXE 1.0.0.4090.
PROLOGUE_TARGETS = [
    ("CHECK_SUCCESS", 0x14C1C00, "40534883ec20488bd9488d510833c048"),
    ("HOOK_SET", 0x14C68D0, "48895c24084889742418574883ec6048"),
    ("CATCH_ING", 0x14C69E0, "48895c24084889742418574883ec6048"),
    ("GET_START", 0x14C6C80, "48895c24084889742418555741544156"),
    ("CONTROL_WAIT", 0x14C6640, "48895c2408574883ec20488bda488bf9"),
    ("CANCEL", 0x14C70E0, "48895c240848896c2418565741544156"),
    ("CASTING", 0x14C5EA0, "488bc448895808555657415441554156"),
    ("LURE_WAIT", 0x14C6610, "48895c2408574883ec20488bda488bf9"),
    ("DEFAULT", 0x14C5350, "48895c24084889742410574883ec3048"),
    ("GET_START2", 0x14C6EC0, "48895c2408574883ec30488bfa488bd9"),
    ("BIG_GET_START2", 0x14C6F10, "48895c240848896c2418488974242057"),
    ("LURE_WAIT_NPC", 0x14C6670, "48895c240848896c2418488974242057"),
    ("REEL_TICK_1", 0x14C48A0, "48895c241048896c241848894c240856"),
    ("PULL_CHECK", 0x14C3600, "488bc44889580848897010488978204c"),
    ("GET_RESULT", 0x14C7A90, "488bc448895820555657415441554156"),
    ("SEND_EVENT", 0x958CBE0, "48895c241048896c2418488974242057"),
    ("INIT_EVENT", 0x1A17720, "40534883ec30c701ffff0000488bd98b"),
]

REQUIRED_EXPORT = "InitializeASI"

# MinHook/internal symbols that must never be exported.
MINHOOK_EXPORT_PREFIXES = ("MH_", "hde32_", "hde64_")
MINHOOK_EXPORT_NAMES = {
    "CreateTrampolineFunction",
    "AllocateBuffer",
    "FreeBuffer",
    "InitializeBuffer",
    "UninitializeBuffer",
    "GetHookTarget",
    "CreateHookLL",
    "EnableHookLL",
    "DisableHookLL",
    "RemoveHookLL",
    "EnableAllHooksLL",
    "DisableAllHooksLL",
    "EnableAllHooks",
    "DisableAllHooks",
    "EnableHook",
    "DisableHook",
    "QueueEnableHook",
    "QueueDisableHook",
    "ApplyQueued",
    "IsExecutableAddress",
    "FillTrampoline",
    "FillHotPatch",
    "GetDebugInfo",
    "CopyInstructions",
    "GetInstructionSize",
    "g_hHeap",
    "g_isLocked",
    "g_pHookList",
    "g_pFixedText",
    "g_pBufferTarget",
    "g_pTrampolines",
    "g_oldProtect",
}

# CRT/DllMain-like noise that is tolerated if the toolchain ever exports it.
BENIGN_EXPORT_RE = re.compile(
    r"^(?:DllMain|dllmain|_DllMainCRTStartup(?:@12)?|_?__?CRT_INIT(?:@12)?|_initterm(?:_e)?|"
    r"_onexit|atexit|_atexit|_cexit|_c_exit|_amsg_exit|_exit|exit|__security_init_cookie|"
    r"__security_check_cookie)$"
)

ALLOWED_IMPORT_DLLS = {
    "kernel32.dll",
    "bcrypt.dll",
    "ntdll.dll",
    "ucrtbase.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
    "msvcp140.dll",
}
ALLOWED_IMPORT_DLL_PREFIXES = ("api-ms-win-crt-",)

FORBIDDEN_IMPORT_DLLS = {
    "winhttp.dll",
    "wininet.dll",
    "ws2_32.dll",
    "wsock32.dll",
    "advapi32.dll",
    "shell32.dll",
    "urlmon.dll",
    "ole32.dll",
    "oleaut32.dll",
    "crypt32.dll",
    "secur32.dll",
    "dnsapi.dll",
    "netapi32.dll",
    "mpr.dll",
    "wintrust.dll",
    "httpapi.dll",
    "webio.dll",
    "dbghelp.dll",
    "psapi.dll",
    "userenv.dll",
    "rpcrt4.dll",
}

FORBIDDEN_IMPORT_EXACT = {
    "socket",
    "connect",
    "send",
    "recv",
    "sendto",
    "recvfrom",
    "bind",
    "listen",
    "accept",
    "closesocket",
    "system",
    "_wsystem",
    "popen",
    "_popen",
    "regclosekey",
    "ntopenkey",
    "zwopenkey",
    "openprocess",
    "winexec",
    "duplicatehandle",
}

FORBIDDEN_IMPORT_PREFIXES = (
    # Networking / URL download
    "winhttp",
    "internetopen",
    "internetconnect",
    "internetreadfile",
    "internetwritefile",
    "httpopenrequest",
    "httpsendrequest",
    "httpqueryinfo",
    "httpaddrequestheaders",
    "urldownload",
    "urlopen",
    "dnsquery",
    "wsastartup",
    "wsasocket",
    "wsaconnect",
    "wsasend",
    "wsarecv",
    "getaddrinfo",
    "gethostbyname",
    "inet_addr",
    "inet_pton",
    # Registry
    "regopen",
    "regcreate",
    "regsetvalue",
    "regqueryvalue",
    "regdelete",
    "regenum",
    "reggetvalue",
    "ntsetvaluekey",
    "ntqueryvaluekey",
    "zwsetvaluekey",
    "zwqueryvaluekey",
    # Cross-process injection / tampering
    "createremotethread",
    "ntcreatethreadex",
    "rtlcreateuserthread",
    "ntqueueapcthread",
    "queueuserapc",
    "writeprocessmemory",
    "readprocessmemory",
    "virtualallocex",
    "virtualprotectex",
    "virtualqueryex",
    "setwindowshook",
    "unhookwindowshook",
    "mapviewoffile",
    "createfilemapping",
    "openfilemapping",
    "createprocess",
    "shellexecute",
    # Service / persistence
    "createservice",
    "openscmanager",
    "startservice",
    "changeserviceconfig",
)

# Same-process thread-freeze APIs are part of upstream MinHook (hook.c) and
# are expected in KERNEL32 imports; listed here for the import summary only.
MINHOOK_EXPECTED_IMPORTS = {
    "createtoolhelp32snapshot",
    "thread32first",
    "thread32next",
    "openthread",
    "suspendthread",
    "resumethread",
    "getthreadcontext",
    "setthreadcontext",
    "flushinstructioncache",
    "virtualprotect",
    "virtualalloc",
    "virtualfree",
    "getsysteminfo",
    "getcurrentprocess",
    "getcurrentthreadid",
}

URL_SCHEME_RE = re.compile(r"https?://", re.IGNORECASE)
OTHER_URL_RE = re.compile(
    r"ftp://|www\.[a-z0-9]|\b[a-z0-9][a-z0-9-]{0,62}\.(?:com|net|org|io|ru|xyz|dev|app|gg|me|co|uk|de|fr|jp|cn|info|biz|top|site|online)/",
    re.IGNORECASE,
)
SENSITIVE_RE = re.compile(
    r"discord(?:app)?\.com|api/webhooks|webhook|telegram|t\.me/|pastebin\.com|ngrok\.|"
    r"raw\.githubusercontent|ghp_[a-z0-9]{10,}|github_pat_[a-z0-9_]{10,}|glpat-[a-z0-9_-]{10,}|"
    r"xox[bp]-[a-z0-9-]{10,}|sk-[a-z0-9]{20,}|bearer\s+[a-z0-9._-]{10,}|authorization\s*:|"
    r"AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"powershell(?:\.exe)?|cmd\.exe|rundll32|schtasks|bitsadmin|certutil|"
    r"HKCU|HKLM|CurrentVersion\\Run|reg\s+add\s+",
    re.IGNORECASE,
)


class Results:
    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0

    def ok(self, message: str) -> None:
        self.passed += 1
        print(f"[PASS] {message}")

    def fail(self, message: str) -> None:
        self.failed += 1
        print(f"[FAIL] {message}")

    def check(self, condition: bool, ok_message: str, fail_message: str) -> bool:
        if condition:
            self.ok(ok_message)
        else:
            self.fail(fail_message)
        return condition

    def info(self, message: str) -> None:
        print(f"[INFO] {message}")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest().upper()


def ascii_context(data: bytes, offset: int, length: int, before: int = 20, after: int = 20) -> str:
    lo = max(0, offset - before)
    hi = min(len(data), offset + length + after)
    chunk = data[lo:hi]
    return "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)


def scan_patterns(data: bytes, patterns: list[re.Pattern[str]], limit: int = 12) -> list[tuple[str, str, int, str]]:
    """Scan raw bytes as Latin-1 ASCII and UTF-16LE text; return (encoding, match, offset, context)."""
    hits: list[tuple[str, str, int, str]] = []
    seen: set[tuple[str, int]] = set()
    decodings = [("ascii", data.decode("latin-1"))]
    even = data[: len(data) & ~1]
    decodings.append(("utf-16le", even.decode("utf-16le", errors="ignore")))
    for encoding, text in decodings:
        for pattern in patterns:
            for match in pattern.finditer(text):
                offset = match.start() if encoding == "ascii" else match.start() * 2
                key = (match.group(0).lower(), offset)
                if key in seen:
                    continue
                seen.add(key)
                snippet = ascii_context(data, offset, max(1, len(match.group(0))))
                hits.append((encoding, match.group(0), offset, snippet))
                if len(hits) >= limit:
                    return hits
    return hits


def is_minhook_export(name: str) -> bool:
    if name in MINHOOK_EXPORT_NAMES:
        return True
    return name.startswith(MINHOOK_EXPORT_PREFIXES)


def is_forbidden_import_func(name: str) -> bool:
    lowered = name.lower()
    if lowered in FORBIDDEN_IMPORT_EXACT:
        return True
    return lowered.startswith(FORBIDDEN_IMPORT_PREFIXES)


def find_bytes_variants(data_lower: bytes, text: str) -> list[tuple[str, int]]:
    """Find an ASCII string in raw bytes, case-insensitively, as ASCII or UTF-16LE."""
    hits: list[tuple[str, int]] = []
    lowered = text.lower()
    ascii_needle = lowered.encode("ascii")
    utf16_needle = lowered.encode("utf-16le")
    pos = data_lower.find(ascii_needle)
    if pos >= 0:
        hits.append(("ASCII", pos))
    pos = data_lower.find(utf16_needle)
    if pos >= 0:
        hits.append(("UTF-16LE", pos))
    return hits


def main() -> int:
    parser = argparse.ArgumentParser(description="Static verifier for CrimsonDesertAutoFishing.asi")
    parser.add_argument(
        "asi",
        nargs="?",
        default=str(DEFAULT_ASI),
        help=f"path to the ASI file (default: {DEFAULT_ASI})",
    )
    args = parser.parse_args()

    asi_path = Path(args.asi)
    results = Results()

    print("== Crimson Desert Auto-Fishing artifact verification ==")
    print(f"Target: {asi_path}")

    if not results.check(asi_path.is_file(), f"file exists: {asi_path}", f"file not found: {asi_path}"):
        print(f"== RESULT: FAIL ({results.failed} failed) ==")
        return 1

    try:
        data = asi_path.read_bytes()
    except OSError as exc:
        results.fail(f"cannot read file: {exc}")
        print(f"== RESULT: FAIL ({results.failed} failed) ==")
        return 1

    file_size = len(data)
    file_sha256 = sha256_file(asi_path)
    print(f"File size : {file_size:,} bytes")
    print(f"File SHA-256: {file_sha256}")

    # --- PE header: PE32+ x64 DLL ------------------------------------------
    try:
        pe = pefile.PE(data=data, fast_load=True)
        pe.parse_data_directories(
            directories=[
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"],
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
            ]
        )
    except pefile.PEFormatError as exc:
        results.fail(f"valid PE file: {exc}")
        print(f"== RESULT: FAIL ({results.failed} failed) ==")
        return 1

    try:
        results.check(
            pe.OPTIONAL_HEADER.Magic == 0x20B,
            f"PE32+ optional header (magic 0x{pe.OPTIONAL_HEADER.Magic:X})",
            f"not PE32+ (magic 0x{pe.OPTIONAL_HEADER.Magic:X}, expected 0x20B)",
        )
        results.check(
            pe.FILE_HEADER.Machine == 0x8664,
            f"x64 machine (IMAGE_FILE_MACHINE_AMD64 0x{pe.FILE_HEADER.Machine:04X})",
            f"not x64 (machine 0x{pe.FILE_HEADER.Machine:04X}, expected 0x8664)",
        )
        results.check(
            bool(pe.FILE_HEADER.Characteristics & 0x2000),
            "DLL characteristic set (IMAGE_FILE_DLL)",
            "IMAGE_FILE_DLL characteristic is not set",
        )

        # --- Exports -------------------------------------------------------
        export_names: list[str] = []
        ordinal_only: list[int] = []
        if hasattr(pe, "DIRECTORY_ENTRY_EXPORT") and pe.DIRECTORY_ENTRY_EXPORT is not None:
            for symbol in pe.DIRECTORY_ENTRY_EXPORT.symbols:
                if symbol.name:
                    export_names.append(symbol.name.decode("utf-8", errors="replace"))
                else:
                    ordinal_only.append(symbol.ordinal)

        results.info(
            "Exports (%d): %s%s"
            % (
                len(export_names) + len(ordinal_only),
                ", ".join(export_names) if export_names else "(none)",
                ("; ordinal-only: " + ", ".join(str(o) for o in ordinal_only)) if ordinal_only else "",
            )
        )

        results.check(
            REQUIRED_EXPORT in export_names,
            f"export '{REQUIRED_EXPORT}' present",
            f"required export '{REQUIRED_EXPORT}' missing",
        )

        minhook_exports = [name for name in export_names if is_minhook_export(name)]
        results.check(
            not minhook_exports,
            "no MinHook/internal symbols exported",
            "MinHook/internal symbols exported: " + ", ".join(sorted(minhook_exports)),
        )

        unexpected_exports = [
            name
            for name in export_names
            if name != REQUIRED_EXPORT and not is_minhook_export(name) and not BENIGN_EXPORT_RE.match(name)
        ]
        if ordinal_only:
            unexpected_exports.extend(f"ordinal#{o}" for o in ordinal_only)
        if unexpected_exports:
            results.fail("unexpected exports: " + ", ".join(sorted(unexpected_exports)))
        else:
            extra_benign = [
                name for name in export_names if name != REQUIRED_EXPORT and BENIGN_EXPORT_RE.match(name)
            ]
            suffix = f" (benign CRT noise: {', '.join(sorted(extra_benign))})" if extra_benign else ""
            results.ok(f"no unexpected exports beyond '{REQUIRED_EXPORT}'{suffix}")

        # --- Imports -------------------------------------------------------
        import_summary: dict[str, list[str]] = {}
        ordinal_imports = 0
        if hasattr(pe, "DIRECTORY_ENTRY_IMPORT") and pe.DIRECTORY_ENTRY_IMPORT is not None:
            for entry in pe.DIRECTORY_ENTRY_IMPORT:
                dll = entry.dll.decode("utf-8", errors="replace").lower()
                names: list[str] = []
                for imported in entry.imports:
                    if imported.name:
                        names.append(imported.name.decode("utf-8", errors="replace"))
                    else:
                        ordinal_imports += 1
                import_summary.setdefault(dll, []).extend(names)

        total_funcs = sum(len(v) for v in import_summary.values()) + ordinal_imports
        summary_parts = [f"{dll} ({len(names)} funcs)" for dll, names in sorted(import_summary.items())]
        results.info(
            "Imports (%d functions across %d DLLs): %s%s"
            % (
                total_funcs,
                len(import_summary),
                ", ".join(summary_parts) if summary_parts else "(none)",
                f", {ordinal_imports} ordinal-only" if ordinal_imports else "",
            )
        )

        forbidden_dlls: list[str] = []
        unexpected_dlls: list[str] = []
        for dll in sorted(import_summary):
            if dll in FORBIDDEN_IMPORT_DLLS:
                forbidden_dlls.append(dll)
            elif dll not in ALLOWED_IMPORT_DLLS and not dll.startswith(ALLOWED_IMPORT_DLL_PREFIXES):
                unexpected_dlls.append(dll)

        if forbidden_dlls:
            results.fail("forbidden imported libraries: " + ", ".join(forbidden_dlls))
        elif unexpected_dlls:
            results.fail("non-allowlisted imported libraries: " + ", ".join(unexpected_dlls))
        else:
            results.ok("all imported libraries are allowlisted (" + ", ".join(sorted(import_summary)) + ")")

        forbidden_funcs: list[str] = []
        for dll, names in sorted(import_summary.items()):
            for name in names:
                if is_forbidden_import_func(name):
                    forbidden_funcs.append(f"{dll}!{name}")
        results.check(
            not forbidden_funcs,
            "no forbidden network/registry/injection/persistence/URL-download imports",
            "forbidden imports: " + ", ".join(sorted(forbidden_funcs)),
        )

        minhook_imports_seen = sorted(
            {
                name
                for names in import_summary.values()
                for name in names
                if name.lower() in MINHOOK_EXPECTED_IMPORTS
            }
        )
        if minhook_imports_seen:
            results.info(
                "same-process thread-freeze/MinHook runtime imports (expected from vendored MinHook): "
                + ", ".join(minhook_imports_seen)
            )

        # --- Strings -------------------------------------------------------
        url_hits = scan_patterns(data, [URL_SCHEME_RE])
        if url_hits:
            for encoding, text, offset, snippet in url_hits:
                results.fail(
                    f"http(s) URL string in {encoding} at 0x{offset:X}: '{text}' context ...{snippet}..."
                )
        else:
            results.ok("no http:// or https:// strings in artifact")

        other_url_hits = scan_patterns(data, [OTHER_URL_RE])
        if other_url_hits:
            for encoding, text, offset, snippet in other_url_hits:
                results.fail(
                    f"other URL/domain indicator in {encoding} at 0x{offset:X}: '{text}' context ...{snippet}..."
                )
        else:
            results.ok("no other URL/domain indicators (ftp://, www., domain-like URLs)")

        sensitive_hits = scan_patterns(data, [SENSITIVE_RE])
        if sensitive_hits:
            for encoding, text, offset, snippet in sensitive_hits:
                results.fail(
                    f"token/secret/persistence indicator in {encoding} at 0x{offset:X}: '{text}' context ...{snippet}..."
                )
        else:
            results.ok("no token, secret, or persistence indicators in artifact strings")

        # --- Expected EXE SHA-256 constant ---------------------------------
        data_lower = data.lower()
        hash_hits = find_bytes_variants(data_lower, REQUIRED_SHA256_FRAGMENT)
        full_hits = find_bytes_variants(data_lower, EXPECTED_EXE_SHA256)
        if hash_hits:
            detail = ", ".join(f"{enc}@0x{off:X}" for enc, off in hash_hits)
            full_note = " (full 64-char hash found)" if full_hits else " (63-char fragment only)"
            results.ok(f"expected EXE SHA-256 constant present: {REQUIRED_SHA256_FRAGMENT} [{detail}{full_note}]")
        else:
            results.fail(f"expected EXE SHA-256 fragment NOT found in file bytes: {REQUIRED_SHA256_FRAGMENT}")

        # --- Hook target prologues -----------------------------------------
        matched_prologues = 0
        for name, rva, prologue_hex in PROLOGUE_TARGETS:
            expected = bytes.fromhex(prologue_hex)
            offset = data.find(expected)
            if offset >= 0:
                matched_prologues += 1
                results.ok(f"prologue {name} @ RVA 0x{rva:X} matched at file offset 0x{offset:X}")
            else:
                results.fail(f"prologue {name} @ RVA 0x{rva:X} NOT found ({prologue_hex})")
        results.info(f"hook target prologues matched: {matched_prologues}/{len(PROLOGUE_TARGETS)}")
    finally:
        pe.close()

    if results.failed == 0:
        print(f"== RESULT: PASS ({results.passed} passed) ==")
        return 0

    print(f"== RESULT: FAIL ({results.failed} failed, {results.passed} passed) ==")
    return 1


if __name__ == "__main__":
    sys.exit(main())
