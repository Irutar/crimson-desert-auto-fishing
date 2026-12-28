#!/usr/bin/env python3
"""Static source audit for Crimson Desert Auto-Fishing (src\\*.cpp and src\\*.h).

Usage:
    python tests/check_source.py [--src PATH]

Checks the source tree for the approved build profile constants, hook wiring,
export, config keys, logging, watchdog/state-reset wiring, version guard, and
absence of forbidden APIs/URLs.
Exit code: 0 only if every check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = REPO_ROOT / "src"

EXPECTED_EXE_SHA256 = "0B51531CCD56E3699C6AEE3101171CA3379A506ED5857308C35D35FB7859FE1E"

CHECK_SUCCESS_RVA = 0x14C1C00
WRONG_CHECK_SUCCESS_RVA = 0x14C1C50

REQUIRED_HOOK_RVAS = [
    ("CHECK_SUCCESS", 0x14C1C00),
    ("HOOK_SET", 0x14C68D0),
    ("CATCH_ING", 0x14C69E0),
    ("GET_START", 0x14C6C80),
    ("CONTROL_WAIT", 0x14C6640),
    ("CANCEL", 0x14C70E0),
    ("CASTING", 0x14C5EA0),
    ("LURE_WAIT", 0x14C6610),
    ("DEFAULT", 0x14C5350),
    ("GET_START2", 0x14C6EC0),
    ("BIG_GET_START2", 0x14C6F10),
    ("LURE_WAIT_NPC", 0x14C6670),
    ("REEL_TICK_1", 0x14C48A0),
    ("PULL_CHECK", 0x14C3600),
    ("GET_RESULT", 0x14C7A90),
    ("SEND_EVENT", 0x958CBE0),
    ("INIT_EVENT", 0x1A17720),
]

REQUIRED_DATA_RVAS = [
    ("CATCH_EVENT_ID", 0x6ED980C),
    ("CATCH_EVENT_VALUE", 0x6ED9810),
    ("REEL_PRESS_ACTION_ID", 0x7011574),
    ("REEL_ROLL_ACTION_ID", 0x70114C8),
]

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

REQUIRED_CONFIG_KEYS = ["Enabled", "SkipStruggle", "CatchDelayMs", "WatchdogTimeoutMs", "LogCatch", "VerboseLog"]
REQUIRED_NUMERIC_DEFAULTS = [
    ("CatchDelayMs default 350", r"(?<![0-9A-Za-z_])350(?![0-9A-Za-z_])"),
    ("WatchdogTimeoutMs default 15000", r"(?<![0-9A-Za-z_])15000(?![0-9A-Za-z_])"),
    ("CatchDelayMs max 5000", r"(?<![0-9A-Za-z_])5000(?![0-9A-Za-z_])"),
    ("WatchdogTimeoutMs min 1000", r"(?<![0-9A-Za-z_])1000(?![0-9A-Za-z_])"),
    ("WatchdogTimeoutMs max 120000", r"(?<![0-9A-Za-z_])120000(?![0-9A-Za-z_])"),
]

FORBIDDEN_API_RE = re.compile(
    r"\b(?:"
    # Networking / URL download
    r"winhttp\w*|internetopen\w*|internetconnect\w*|internetreadfile\w*|internetwritefile\w*|"
    r"httpopenrequest\w*|httpsendrequest\w*|httpqueryinfo\w*|urldownload\w*|urlopen\w*|"
    r"wsastartup|wsasocket\w*|getaddrinfo|gethostbyname|dnsquery\w*|"
    r"socket|connect|send|recv|sendto|recvfrom|bind|listen|accept|closesocket|"
    # Registry
    r"regopen\w*|regcreate\w*|regsetvalue\w*|regqueryvalue\w*|regdelete\w*|regenum\w*|"
    r"regclosekey|reggetvalue\w*|ntopenkey|zwopenkey|ntsetvaluekey|zwsetvaluekey|"
    # Cross-process injection / tampering
    r"openprocess|createremotethread\w*|ntcreatethreadex|rtlcreateuserthread|ntqueueapcthread|queueuserapc|"
    r"writeprocessmemory|readprocessmemory|virtualallocex\w*|virtualprotectex|virtualqueryex|"
    r"setwindowshookex[aw]?|unhookwindowshookex|mapviewoffile\w*|createfilemapping[aw]|openfilemapping[aw]|"
    r"duplicatehandle|"
    # Process execution / persistence
    r"createprocess[aw]?|shellexecute\w*|winexec|system|_wsystem|popen|_popen|"
    r"createservice[aw]?|openscmanager[aw]?|startservice[aw]?|changeserviceconfig[aw]?"
    r")\b",
    re.IGNORECASE,
)

FORBIDDEN_HEADER_RE = re.compile(
    r'#\s*include\s*[<"](?:winhttp|wininet|winsock2?|ws2tcpip|wsipx|mswsock|winreg|urlmon|winsvc|'
    r'tlhelp32|psapi|shellapi|userenv|wintrust|crypt32)\.h[>"]',
    re.IGNORECASE,
)

FORBIDDEN_PRAGMA_LIB_RE = re.compile(
    r'#\s*pragma\s+comment\s*\(\s*lib\s*,\s*"[^"]*'
    r'(?:winhttp|wininet|ws2_32|wsock32|advapi32|shell32|urlmon|ole32|oleaut32|crypt32|userenv)'
    r'[^"]*"\s*\)',
    re.IGNORECASE,
)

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

BYTE_TOKEN_RE = re.compile(r"0x([0-9A-Fa-f]{2})(?![0-9A-Fa-f])|\\x([0-9A-Fa-f]{2})")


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


def strip_comments(text: str) -> tuple[str, list[tuple[int, str]]]:
    """Remove // and /* */ comments (keeping strings intact). Returns (code, comments)."""
    out: list[str] = []
    comments: list[tuple[int, str]] = []
    i = 0
    n = len(text)
    line = 1
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            start = i
            start_line = line
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            comments.append((start_line, text[start:i]))
            out.append(" ")
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            start = i
            start_line = line
            i += 2
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                if text[i] == "\n":
                    line += 1
                i += 1
            i = min(n, i + 2)
            comments.append((start_line, text[start:i]))
            out.append(" ")
            continue
        if c in ('"', "'"):
            quote = c
            out.append(c)
            i += 1
            while i < n:
                ch = text[i]
                out.append(ch)
                if ch == "\\" and i + 1 < n:
                    out.append(text[i + 1])
                    i += 2
                    continue
                if ch == "\n":
                    line += 1
                i += 1
                if ch == quote:
                    break
            continue
        if c == "\n":
            line += 1
        out.append(c)
        i += 1
    return "".join(out), comments


def blank_string_literals(code: str) -> str:
    """Replace the contents of string/char literals with spaces (keeps line layout).

    Used for identifier scans so words inside human-readable format strings
    (e.g. "event send") are not mistaken for Win32 API calls.
    """
    out: list[str] = []
    i = 0
    n = len(code)
    while i < n:
        c = code[i]
        if c in ('"', "'"):
            quote = c
            out.append(c)
            i += 1
            while i < n:
                ch = code[i]
                if ch == "\\" and i + 1 < n:
                    out.append("  ")
                    i += 2
                    continue
                if ch == "\n":
                    out.append("\n")
                    i += 1
                    continue
                if ch == quote:
                    out.append(ch)
                    i += 1
                    break
                out.append(" ")
                i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def line_snippet(text: str, index: int, limit: int = 130) -> tuple[int, str]:
    line_no = text.count("\n", 0, index) + 1
    start = text.rfind("\n", 0, index) + 1
    end = text.find("\n", index)
    if end < 0:
        end = len(text)
    snippet = text[start:end].strip()
    if len(snippet) > limit:
        snippet = snippet[: limit - 3] + "..."
    return line_no, snippet


def find_matches(records: list[dict], pattern: re.Pattern[str], field: str = "code") -> list[tuple[str, int, str]]:
    hits: list[tuple[str, int, str]] = []
    for rec in records:
        text = rec[field]
        for match in pattern.finditer(text):
            line_no, snippet = line_snippet(rec["code"], match.start())
            hits.append((rec["rel"], line_no, snippet))
    return hits


def hex_literal_pattern(value: int) -> re.Pattern[str]:
    return re.compile(rf"(?<![0-9A-Fa-f])0x0*{value:X}(?![0-9A-Fa-f])", re.IGNORECASE)


def format_hits(hits: list[tuple[str, int, str]], limit: int = 8) -> str:
    shown = [f"{rel}:{line}: {snippet}" for rel, line, snippet in hits[:limit]]
    if len(hits) > limit:
        shown.append(f"... (+{len(hits) - limit} more)")
    return "; ".join(shown)


def count_matches(records: list[dict], pattern: re.Pattern[str], exclude: tuple[str, ...] = ()) -> int:
    total = 0
    for rec in records:
        if exclude and rec["rel"] in exclude:
            continue
        total += len(pattern.findall(rec["code"]))
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description="Static source audit for Crimson Desert Auto-Fishing")
    parser.add_argument("--src", default=str(DEFAULT_SRC), help=f"source directory (default: {DEFAULT_SRC})")
    args = parser.parse_args()

    src_dir = Path(args.src)
    results = Results()
    print("== Crimson Desert Auto-Fishing source audit ==")
    print(f"Source directory: {src_dir}")

    if not src_dir.is_dir():
        results.fail(f"source directory not found: {src_dir}")
        print(f"== RESULT: FAIL ({results.failed} failed) ==")
        return 1

    paths = sorted(list(src_dir.rglob("*.cpp")) + list(src_dir.rglob("*.h")))
    records: list[dict] = []
    for path in paths:
        raw = path.read_text(encoding="utf-8", errors="replace")
        code, comments = strip_comments(raw)
        try:
            rel = path.relative_to(REPO_ROOT).as_posix()
        except ValueError:
            rel = path.relative_to(src_dir).as_posix()
        records.append(
            {
                "rel": rel,
                "raw": raw,
                "code": code,
                "code_no_strings": blank_string_literals(code),
                "comments": comments,
            }
        )

    if not results.check(
        bool(records), f"source files discovered: {len(records)} files", "no .cpp/.h files found under src"
    ):
        print(f"== RESULT: FAIL ({results.failed} failed) ==")
        return 1

    # 1. CHECK_SUCCESS RVA 0x14C1C00 present and wired to a hook.
    check_success_pattern = hex_literal_pattern(CHECK_SUCCESS_RVA)
    hits = find_matches(records, check_success_pattern)
    results.check(
        bool(hits),
        "CHECK_SUCCESS RVA 0x14C1C00 present in source code",
        "CHECK_SUCCESS RVA 0x14C1C00 missing from source code",
    )

    wired_files = []
    for rec in records:
        code = rec["code"]
        if "MH_CreateHook" in code and ("kCheckSuccess" in code or check_success_pattern.search(code)):
            wired_files.append(rec["rel"])
    results.check(
        bool(wired_files),
        "CHECK_SUCCESS RVA wired into hook installation ("
        + (", ".join(wired_files) if wired_files else "none")
        + ")",
        "no source file both references MH_CreateHook and targets CHECK_SUCCESS (0x14C1C00)",
    )

    # 2. Wrong CHECK_SUCCESS RVA 0x14C1C50 must never appear in code (comments allowed).
    wrong_rva_pattern = re.compile(r"(?<![0-9A-Fa-f])14C1C50(?![0-9A-Fa-f])", re.IGNORECASE)
    wrong_code_hits = find_matches(records, wrong_rva_pattern)
    comment_mentions: list[str] = []
    for rec in records:
        for line_no, comment_text in rec["comments"]:
            if wrong_rva_pattern.search(comment_text):
                snippet = comment_text.strip()
                if len(snippet) > 110:
                    snippet = snippet[:107] + "..."
                comment_mentions.append(f"{rec['rel']}:{line_no}: {snippet}")
    if wrong_code_hits:
        results.fail(
            "wrong CHECK_SUCCESS RVA 0x14C1C50 used in source code: " + format_hits(wrong_code_hits)
        )
    else:
        allowed_note = (
            " (comment mentions allowed: " + "; ".join(comment_mentions[:4]) + ")"
            if comment_mentions
            else " (0 comment mentions)"
        )
        results.ok("wrong CHECK_SUCCESS RVA 0x14C1C50 not used in code" + allowed_note)

    # 3. All verified hook/call RVAs present.
    missing_rvas = []
    for name, rva in REQUIRED_HOOK_RVAS:
        pattern = hex_literal_pattern(rva)
        if not any(pattern.search(rec["code"]) for rec in records):
            missing_rvas.append(f"{name}=0x{rva:X}")
    results.check(
        not missing_rvas,
        f"verified hook/call RVAs present ({len(REQUIRED_HOOK_RVAS) - len(missing_rvas)}/{len(REQUIRED_HOOK_RVAS)})",
        "missing hook/call RVAs: " + ", ".join(missing_rvas),
    )

    # 4. All 16-byte prologues present as contiguous byte tokens.
    streams = {}
    for rec in records:
        token_bytes = bytes(int(m.group(1) or m.group(2), 16) for m in BYTE_TOKEN_RE.finditer(rec["code"]))
        streams[rec["rel"]] = token_bytes
    missing_prologues = []
    matched_prologues = 0
    for name, rva, hex_str in PROLOGUE_TARGETS:
        needle = bytes.fromhex(hex_str)
        if any(needle in stream for stream in streams.values()):
            matched_prologues += 1
        else:
            missing_prologues.append(f"{name}@0x{rva:X}")
    results.check(
        not missing_prologues,
        f"verified 16-byte hook prologues present in source ({matched_prologues}/{len(PROLOGUE_TARGETS)})",
        "missing prologue byte sequences: " + ", ".join(missing_prologues),
    )

    # 5. MinHook integration.
    minhook_api = ["MH_Initialize", "MH_CreateHook", "MH_EnableHook", "MH_RemoveHook", "MH_Uninitialize"]
    missing_mh = [
        api for api in minhook_api if not any(re.search(rf"\b{api}\s*\(", rec["code"]) for rec in records)
    ]
    mh_create_count = sum(len(re.findall(r"\bMH_CreateHook\s*\(", rec["code"])) for rec in records)
    results.check(
        not missing_mh and mh_create_count >= 2,
        f"MinHook integration present (MH_Initialize/MH_CreateHook x{mh_create_count}/MH_EnableHook/MH_RemoveHook/MH_Uninitialize)",
        "MinHook integration incomplete; missing: "
        + (", ".join(missing_mh) if missing_mh else f"MH_CreateHook sites (found {mh_create_count}, need >= 2: core table + dynamic input hook)"),
    )

    # 6. InitializeASI export.
    export_ok = False
    init_asi_hits = []
    for rec in records:
        code = rec["code"]
        for match in re.finditer(r"\bInitializeASI\b", code):
            line_no, _ = line_snippet(code, match.start())
            init_asi_hits.append(f"{rec['rel']}:{line_no}")
            window = code[max(0, match.start() - 260) : match.end() + 60]
            if re.search(r"dllexport", window) and re.search(r'extern\s+"C"', window):
                export_ok = True
    if export_ok:
        results.ok("InitializeASI export declared (extern \"C\" __declspec(dllexport))")
    else:
        results.fail(
            "InitializeASI export declaration not found (need extern \"C\" + dllexport); InitializeASI references: "
            + (", ".join(init_asi_hits) if init_asi_hits else "none")
        )

    # 7. Hook ABI signatures.
    def abi_regex(ret: str, param_types: list[str]) -> str:
        args = r"\s*,\s*".join(rf"{p}\s*(?:[A-Za-z_]\w*)?" for p in param_types)
        return rf"{ret}\s*\(\s*__fastcall\s*\*\s*\)\s*\(\s*{args}\s*\)"

    void_ptr = r"void\s*\*"
    abi_checks = [
        (
            "state handler void(*)(void*,void*)",
            r"using\s+FnStateHandler\s*=\s*" + abi_regex("void", [void_ptr, void_ptr]),
        ),
        ("CheckSuccess uint8_t(*)(int64_t)", abi_regex(r"uint8_t", [r"int64_t"])),
        ("GetResult uint8_t(*)(void*,void*)", abi_regex(r"uint8_t", [void_ptr, void_ptr])),
        ("ReelTick void(*)(void*,void*,void*,void*)", abi_regex("void", [void_ptr, void_ptr, void_ptr, void_ptr])),
        ("PullCheck void(*)(void*,void*,void*,float)", abi_regex("void", [void_ptr, void_ptr, void_ptr, r"float"])),
        ("InitEvent void(*)(void*,void*)", abi_regex("void", [void_ptr, void_ptr])),
        (
            "SendEvent void(*)(int64_t,void*,void*,int64_t)",
            abi_regex("void", [r"int64_t", void_ptr, void_ptr, r"int64_t"]),
        ),
    ]
    missing_abi = [
        label for label, pattern in abi_checks if not any(re.search(pattern, rec["code"]) for rec in records)
    ]
    results.check(
        not missing_abi,
        f"hook ABI signatures present ({len(abi_checks) - len(missing_abi)}/{len(abi_checks)}: __fastcall, uint8_t returns, float arg)",
        "missing hook ABI signature patterns: " + ", ".join(missing_abi),
    )

    # 8. Dynamic input vtable hook with target validation and bounded retries.
    input_tokens = (
        "TryInstallInputHookImpl",
        "TryInstallInputHook",
        "ResolveInputVtableTarget",
        "IsGameExecutableAddress",
        "IsExternalJumpDetour",
        "hkIsInputActive",
        "kInputVtableSlotOffset",
        "ReadActionIdGlobal",
        "kMinPlausibleActionId",
        "kMaxInputHookInstallFailures",
        "kInputHookGaveUp",
        "MH_CreateHook",
        "MH_RemoveHook",
    )
    input_ok = False
    for rec in records:
        code = rec["code"]
        if (
            all(token in code for token in input_tokens)
            and re.search(r"&\s*hkIsInputActive\b", code)
            and re.search(r"catch\s*\(\s*\.\.\.\s*\)", code)
        ):
            input_ok = True
    results.check(
        input_ok,
        "dynamic input vtable hook present (executable-range + external-jmp target validation, self-hook guard, "
        "bounded retries, noexcept wrapper, action-id plausibility)",
        "dynamic input hook evidence missing (need TryInstallInputHookImpl/TryInstallInputHook + "
        "ResolveInputVtableTarget + IsGameExecutableAddress + IsExternalJumpDetour + &hkIsInputActive guard + "
        "ReadActionIdGlobal/kMinPlausibleActionId + kMaxInputHookInstallFailures/kInputHookGaveUp + catch(...) + "
        "MH_CreateHook/MH_RemoveHook in the same file)",
    )

    # 9. Data globals and event validation.
    missing_data = [
        f"{name}=0x{rva:X}"
        for name, rva in REQUIRED_DATA_RVAS
        if not any(hex_literal_pattern(rva).search(rec["code"]) for rec in records)
    ]
    results.check(
        not missing_data,
        f"event/input data globals present ({len(REQUIRED_DATA_RVAS) - len(missing_data)}/{len(REQUIRED_DATA_RVAS)})",
        "missing data global RVAs: " + ", ".join(missing_data),
    )

    event_tokens = (
        "kInitEvent",
        "kSendEvent",
        "kEventId",
        "kEventValueBits",
        "kMaxEventId",
        "IsEventSent",
        "TryBeginEventSend",
        "EndEventSend",
        "IsReadableRange",
        "TryClaimCatchLog",
        "MarkEventSent",
    )
    event_guard_ok = False
    for rec in records:
        code = rec["code"]
        if (
            "MH_CreateHook" in code
            and all(tok in code for tok in event_tokens)
            and re.search(r"0xFFFFFFFF", code, re.IGNORECASE)
        ):
            event_guard_ok = True
    results.check(
        event_guard_ok,
        "catch event validation guards present (init/send targets, event id/value globals, 0xFFFFFFFF + kMaxEventId "
        "checks, IsEventSent gate, single in-flight TryBeginEventSend/EndEventSend claim, readable target, "
        "TryClaimCatchLog one-shot logging)",
        "catch event validation evidence missing (need kInitEvent/kSendEvent/kEventId/kEventValueBits/kMaxEventId/"
        "0xFFFFFFFF guard/IsEventSent/TryBeginEventSend/EndEventSend/IsReadableRange/TryClaimCatchLog/MarkEventSent "
        "in hook source)",
    )

    # 10. Forbidden APIs / headers / libs / URLs / secrets.
    api_hits = find_matches(records, FORBIDDEN_API_RE, field="code_no_strings")
    results.check(
        not api_hits,
        "forbidden Win32 APIs absent from source code (network/registry/injection/persistence/URL download)",
        "forbidden Win32 API references: " + format_hits(api_hits),
    )

    header_hits = find_matches(records, FORBIDDEN_HEADER_RE)
    lib_hits = find_matches(records, FORBIDDEN_PRAGMA_LIB_RE)
    results.check(
        not header_hits and not lib_hits,
        "forbidden headers/library pragmas absent (winhttp/wininet/winsock/winreg/urlmon/winsvc/advapi32/shell32/...)",
        "forbidden includes/libs: " + format_hits(header_hits + lib_hits),
    )

    url_hits = find_matches(records, URL_SCHEME_RE)
    other_url_hits = find_matches(records, OTHER_URL_RE)
    sensitive_hits = find_matches(records, SENSITIVE_RE)
    results.check(
        not url_hits and not other_url_hits and not sensitive_hits,
        "no URLs, webhook/token indicators, or secret patterns in source code",
        "URL/secret indicators: " + format_hits(url_hits + other_url_hits + sensitive_hits),
    )

    # 11. Config keys, defaults/ranges, file names.
    missing_keys = [
        key
        for key in REQUIRED_CONFIG_KEYS
        if not any(re.search(rf"""["']{key}["']""", rec["code"], re.IGNORECASE) for rec in records)
    ]
    results.check(
        not missing_keys,
        f"required INI config keys present ({len(REQUIRED_CONFIG_KEYS) - len(missing_keys)}/{len(REQUIRED_CONFIG_KEYS)}: "
        + ", ".join(REQUIRED_CONFIG_KEYS)
        + ")",
        "missing config keys: " + ", ".join(missing_keys),
    )

    missing_defaults = [
        label
        for label, pattern in REQUIRED_NUMERIC_DEFAULTS
        if not any(re.search(pattern, rec["code"]) for rec in records)
    ]
    results.check(
        not missing_defaults,
        "config defaults and clamp bounds present (CatchDelayMs 350 [max 5000], WatchdogTimeoutMs 15000 [min 1000, max 120000])",
        "missing config defaults/bounds: " + ", ".join(missing_defaults),
    )

    ini_name_ok = any("CrimsonDesertAutoFishing.ini" in rec["code"] for rec in records)
    log_name_ok = any("CrimsonDesertAutoFishing.log" in rec["code"] for rec in records)
    results.check(
        ini_name_ok and log_name_ok,
        "INI and log file names present (CrimsonDesertAutoFishing.ini, CrimsonDesertAutoFishing.log)",
        "missing file name(s): "
        + ", ".join(n for n, ok in (("CrimsonDesertAutoFishing.ini", ini_name_ok), ("CrimsonDesertAutoFishing.log", log_name_ok)) if not ok),
    )

    # 12. Logging wiring.
    logger_files = ("src/logger.cpp", "src/logger.h")
    log_init_calls = count_matches(records, re.compile(r"\bLogInit\s*\("), exclude=logger_files)
    log_write_files = sorted(
        {
            rec["rel"]
            for rec in records
            if rec["rel"] not in logger_files and re.search(r"\bLogWrite\s*\(", rec["code"])
        }
    )
    rate_limited_ok = count_matches(records, re.compile(r"\bLogWriteRateLimited\s*\("), exclude=logger_files) > 0
    verbose_ok = count_matches(records, re.compile(r"\bLogSetVerbose\s*\("), exclude=logger_files) > 0
    log_catch_ok = any(re.search(r"\bShouldLogCatch\s*\(", rec["code"]) for rec in records)
    results.check(
        log_init_calls >= 1 and len(log_write_files) >= 3 and rate_limited_ok and verbose_ok and log_catch_ok,
        f"logging wired (LogInit calls={log_init_calls}, LogWrite in {len(log_write_files)} files, "
        f"rate-limited={rate_limited_ok}, verbose={verbose_ok}, LogCatch gating={log_catch_ok})",
        "logging wiring incomplete (need LogInit call, LogWrite in >=3 non-logger files, "
        "LogWriteRateLimited, LogSetVerbose, ShouldLogCatch)",
    )

    # 13. Version guard fail-closed evidence and ordering.
    hash_ok = any(EXPECTED_EXE_SHA256.lower() in rec["code"].lower() for rec in records)
    refused_hits = []
    for rec in records:
        for match in re.finditer(r"REFUSED:\s*executable profile mismatch", rec["code"]):
            line_no, _ = line_snippet(rec["code"], match.start())
            refused_hits.append(f"{rec['rel']}:{line_no}")
    order_ok = False
    order_origin = ""
    for rec in records:
        code = rec["code"]
        verify_idx = code.find("VerifyGameProfile(")
        install_idx = code.find("InstallFishingHooks(")
        if verify_idx >= 0 and install_idx >= 0 and verify_idx < install_idx:
            if re.search(r"if\s*\(\s*!\s*VerifyGameProfile\b", code) and "return" in code[verify_idx:install_idx]:
                order_ok = True
                order_origin = rec["rel"]
    targets_used = any(
        "kVerifiedTargets" in rec["code"] and "version_guard" in rec["rel"] for rec in records
    )
    results.check(
        hash_ok and bool(refused_hits) and order_ok and targets_used,
        "version guard fail-closed evidence (SHA-256 constant, 'REFUSED: executable profile mismatch', "
        f"VerifyGameProfile-before-InstallFishingHooks in {order_origin or 'n/a'}, kVerifiedTargets prologue table used)",
        "version guard evidence incomplete: "
        + ", ".join(
            part
            for part, ok in (
                ("SHA-256 constant", hash_ok),
                ("REFUSED log string", bool(refused_hits)),
                ("VerifyGameProfile before InstallFishingHooks with failure return", order_ok),
                ("kVerifiedTargets used by version_guard", targets_used),
            )
            if not ok
        ),
    )

    # 14. Watchdog wiring (with race-safe episode disarm).
    state_files = ("src/state.cpp", "src/state.h")
    watchdog_calls = count_matches(records, re.compile(r"\bCheckWatchdog\s*\("), exclude=state_files)
    watchdog_log_ok = any("WATCHDOG" in rec["code"] for rec in records)
    watchdog_cas_ok = any("g_catchStartMs.compare_exchange_strong" in rec["code"] for rec in records)
    results.check(
        watchdog_calls >= 2 and watchdog_log_ok and watchdog_cas_ok,
        f"watchdog wired (CheckWatchdog call sites outside state.cpp/h: {watchdog_calls}; "
        f"WATCHDOG log={watchdog_log_ok}; episode CAS disarm={watchdog_cas_ok})",
        f"watchdog wiring incomplete (CheckWatchdog call sites outside state.cpp/h={watchdog_calls}, "
        f"WATCHDOG log={watchdog_log_ok}, episode CAS disarm={watchdog_cas_ok})",
    )

    # 15. State arm-once transition (CATCH_ING is a per-tick handler).
    arm_once_ok = False
    arm_cas_ok = any(
        re.search(r"\bbool\s+Arm\s*\(", rec["code"]) and "g_armed.compare_exchange_strong" in rec["code"]
        for rec in records
    )
    catch_ing_ok = any(
        "state::Arm" in rec["code"]
        and re.search(r"\bflag\s*==\s*2\b", rec["code"])
        and "state::Reset" in rec["code"]
        for rec in records
    )
    if arm_cas_ok and catch_ing_ok:
        arm_once_ok = True
    results.check(
        arm_once_ok,
        "state arm-once transition present (bool Arm() with g_armed CAS; CATCH_ING flag==2 resets instead of arming)",
        "state arm-once evidence missing (need bool state::Arm with g_armed.compare_exchange_strong and "
        "CATCH_ING flag==2 -> state::Reset branch)",
    )

    # 16. State arm/reset/configure wiring.
    arm_calls = count_matches(records, re.compile(r"\bstate::Arm\s*\("), exclude=state_files)
    reset_calls = count_matches(records, re.compile(r"\bstate::Reset\s*\("), exclude=state_files)
    configure_calls = count_matches(records, re.compile(r"\bstate::Configure\s*\("))
    mark_sent_calls = count_matches(records, re.compile(r"\bstate::MarkEventSent\s*\("))
    force_calls = count_matches(records, re.compile(r"\bstate::IsForceReady\s*\("))
    results.check(
        arm_calls >= 1 and reset_calls >= 1 and configure_calls >= 1 and mark_sent_calls >= 1 and force_calls >= 1,
        f"state arm/reset/configure wired (Arm={arm_calls}, Reset={reset_calls}, Configure={configure_calls}, "
        f"MarkEventSent={mark_sent_calls}, IsForceReady={force_calls})",
        f"state wiring incomplete (Arm={arm_calls}, Reset={reset_calls}, Configure={configure_calls}, "
        f"MarkEventSent={mark_sent_calls}, IsForceReady={force_calls})",
    )

    if results.failed == 0:
        print(f"== RESULT: PASS ({results.passed} passed) ==")
        return 0

    print(f"== RESULT: FAIL ({results.failed} failed, {results.passed} passed) ==")
    return 1


if __name__ == "__main__":
    sys.exit(main())
