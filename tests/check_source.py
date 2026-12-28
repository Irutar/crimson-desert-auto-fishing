#!/usr/bin/env python3
"""Static source audit for Crimson Desert Auto-Fishing (src\\*.cpp and src\\*.h).

Usage:
    python tests/check_source.py [--src PATH]

Checks the source tree for the approved build profile constants, hook wiring,
export, watchdog/state-reset wiring, version guard, and absence of forbidden
APIs/URLs. Also verifies the dual compile-time profile split (AF_DIAGNOSTICS):

  * Consumer release (AF_DIAGNOSTICS undefined): config.cpp/logger.cpp are not
    compiled or linked; logging compiles to no-op macros; main.cpp builds no
    log/INI paths and never calls LogInit/LoadOrCreateConfig; fixed constants
    350 ms / 15000 ms; no log/INI/config-key strings or write APIs in
    consumer TUs.
  * Diagnostics (AF_DIAGNOSTICS defined): INI config keys/template + logging
    wiring retained (LogInit, LogWrite, LogWriteRateLimited, LogSetVerbose,
    ShouldLogCatch).

Exit code: 0 only if every check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import codecs
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = REPO_ROOT / "src"

EXPECTED_EXE_SHA256 = "0B51531CCD56E3699C6AEE3101171CA3379A506ED5857308C35D35FB7859FE1E"
# Mod version tracks the supported game build (user decision: mod version == game build).
EXPECTED_MOD_VERSION = "2.07.03"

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


DIAGNOSTICS_ONLY_TU_BASENAMES = {"config.h", "config.cpp", "logger.cpp"}
PROFILE_DIRECTIVE_RE = re.compile(r"^#\s*(ifdef|ifndef|if|elif|else|endif)\b(.*)$")


def project_profiles(text: str) -> tuple[str, str]:
    """Split comment-stripped source into (consumer-active, diagnostics-active) text.

    `#ifdef AF_DIAGNOSTICS` blocks belong to the diagnostics projection; the
    matching `#else` branch belongs to the consumer projection; everything
    outside AF_DIAGNOSTICS conditionals is shared. Non-AF conditionals are
    treated as active in both projections (the source tree does not use them
    for profile differences).
    """

    consumer_lines: list[str] = []
    diag_lines: list[str] = []
    # Each stack entry: None for unrelated conditionals, True when the current
    # branch is diagnostics-only, False when the current branch is consumer-only.
    stack: list[bool | None] = []
    for raw in text.splitlines():
        match = PROFILE_DIRECTIVE_RE.match(raw.strip())
        if match:
            kind, rest = match.group(1), match.group(2)
            if kind in ("ifdef", "ifndef", "if"):
                if "AF_DIAGNOSTICS" in rest:
                    negated = kind == "ifndef" or (
                        kind == "if" and re.search(r"!\s*defined\s*\(\s*AF_DIAGNOSTICS\s*\)", rest)
                    )
                    stack.append(not negated)  # then-branch is diagnostics-only unless negated
                else:
                    stack.append(None)
                continue
            if kind == "else":
                if stack and stack[-1] is not None:
                    stack[-1] = not stack[-1]
                continue
            if kind == "elif":
                continue
            if kind == "endif":
                if stack:
                    stack.pop()
                continue

        in_consumer = True
        in_diag = True
        for entry in stack:
            if entry is None:
                continue
            if entry:
                in_consumer = False
            else:
                in_diag = False
        if in_consumer:
            consumer_lines.append(raw)
        if in_diag:
            diag_lines.append(raw)
    return "\n".join(consumer_lines), "\n".join(diag_lines)


def join_bat_commands(text: str) -> list[str]:
    """Join `^` continuations in a .bat file into logical commands (comments dropped)."""
    commands: list[str] = []
    current = ""
    for raw in text.splitlines():
        line = raw.rstrip()
        stripped = line.strip()
        if not current and (not stripped or stripped.lower().startswith("rem ") or stripped.startswith("::")):
            continue
        if line.endswith("^"):
            current += line[:-1] + " "
            continue
        current += line
        if current.strip():
            commands.append(current.strip())
        current = ""
    if current.strip():
        commands.append(current.strip())
    return commands


def decode_cpp_string_literals(fragment: str) -> str:
    """Decode the concatenated narrow string literals in a C++ initializer fragment."""
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', fragment)
    return codecs.decode("".join(parts), "unicode_escape")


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

    # Compile-time profile projections: consumer (AF_DIAGNOSTICS undefined) and
    # diagnostics (AF_DIAGNOSTICS defined). config.h/config.cpp/logger.cpp are
    # diagnostics-only translation units (not compiled into the consumer ASI).
    projections: dict[str, dict[str, str]] = {}
    for rec in records:
        consumer_text, diag_text = project_profiles(rec["code"])
        projections[rec["rel"]] = {"consumer": consumer_text, "diag": diag_text}

    def is_diag_only_tu(rel: str) -> bool:
        return rel.rsplit("/", 1)[-1] in DIAGNOSTICS_ONLY_TU_BASENAMES

    def project_for(basename: str, profile: str) -> str:
        return "\n".join(
            projections[rec["rel"]][profile]
            for rec in records
            if rec["rel"].rsplit("/", 1)[-1] == basename
        )

    consumer_all = "\n".join(
        projections[rec["rel"]]["consumer"] for rec in records if not is_diag_only_tu(rec["rel"])
    )
    diag_all = "\n".join(projections[rec["rel"]]["diag"] for rec in records)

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

    # 11. Dual-profile config: diagnostics retains the INI keys/template; consumer has none.
    diag_config_code = project_for("config.cpp", "diag") + "\n" + project_for("config.h", "diag")
    missing_keys = [
        key for key in REQUIRED_CONFIG_KEYS if not re.search(rf"""["']{key}["']""", diag_config_code, re.IGNORECASE)
    ]
    results.check(
        not missing_keys,
        f"diagnostics INI config keys present ({len(REQUIRED_CONFIG_KEYS) - len(missing_keys)}/{len(REQUIRED_CONFIG_KEYS)}: "
        + ", ".join(REQUIRED_CONFIG_KEYS)
        + ")",
        "missing diagnostics config keys in config.cpp/config.h: " + ", ".join(missing_keys),
    )

    missing_defaults = [
        label for label, pattern in REQUIRED_NUMERIC_DEFAULTS if not re.search(pattern, diag_config_code)
    ]
    results.check(
        not missing_defaults,
        "diagnostics config defaults/clamp bounds present (CatchDelayMs 350 [max 5000], WatchdogTimeoutMs 15000 [min 1000, max 120000])",
        "missing diagnostics config defaults/bounds: " + ", ".join(missing_defaults),
    )

    # Diagnostics INI template (config\CrimsonDesertAutoFishing.ini) must exist,
    # be marked diagnostics/test-only, and be byte-identical to the embedded
    # kDefaultIni that the diagnostics build writes when the INI is missing.
    ini_path = REPO_ROOT / "config" / "CrimsonDesertAutoFishing.ini"
    ini_problems: list[str] = []
    ini_bytes = b""
    ini_text = ""
    if not ini_path.is_file():
        ini_problems.append("config/CrimsonDesertAutoFishing.ini missing")
    else:
        ini_bytes = ini_path.read_bytes()
        ini_text = ini_bytes.decode("ascii", errors="replace")
        if not re.search(r"diagnostics", ini_text, re.IGNORECASE) or not re.search(r"test build", ini_text, re.IGNORECASE):
            ini_problems.append("header does not mark the template diagnostics/test-build only")
        if "[AutoFishing]" not in ini_text:
            ini_problems.append("missing [AutoFishing] section")
        for expected_line in ("Enabled=1", "SkipStruggle=1", "CatchDelayMs=350", "WatchdogTimeoutMs=15000",
                              "LogCatch=1", "VerboseLog=0"):
            if not re.search(rf"(?m)^{re.escape(expected_line)}\s*$", ini_text):
                ini_problems.append(f"missing default line {expected_line}")
        m_default = re.search(r"const char kDefaultIni\[\] =\n(.*?);\n", project_for("config.cpp", "diag"), re.S)
        if not m_default:
            ini_problems.append("kDefaultIni literal not found in config.cpp")
        elif decode_cpp_string_literals(m_default.group(1)).encode("ascii", errors="replace") != ini_bytes:
            ini_problems.append("kDefaultIni differs from config/CrimsonDesertAutoFishing.ini")
    results.check(
        not ini_problems,
        f"diagnostics INI template present, diagnostics-only header, matches embedded kDefaultIni ({len(ini_bytes)} bytes)",
        "diagnostics INI template problems: " + "; ".join(ini_problems),
    )

    # 11b. Version consistency: mod version == supported game build version.
    common_version_match = re.search(r'kModVersion\s*=\s*"([^"]+)"', project_for("common.h", "consumer"))
    common_version = common_version_match.group(1) if common_version_match else ""
    ini_version_match = re.search(r"Auto-Fishing v(\d+\.\d+\.\d+)", ini_text)
    ini_version = ini_version_match.group(1) if ini_version_match else ""
    version_problems: list[str] = []
    if common_version != EXPECTED_MOD_VERSION:
        version_problems.append(f"common.h kModVersion='{common_version}' != '{EXPECTED_MOD_VERSION}'")
    if ini_version != EXPECTED_MOD_VERSION:
        version_problems.append(f"INI banner version='{ini_version}' != '{EXPECTED_MOD_VERSION}'")
    if common_version != ini_version:
        version_problems.append(f"kModVersion '{common_version}' and INI banner version '{ini_version}' differ")
    results.check(
        not version_problems,
        f"mod version matches supported game build ({EXPECTED_MOD_VERSION}: kModVersion + diagnostics INI banner + embedded default)",
        "version consistency problems: " + "; ".join(version_problems),
    )

    # 12. Dual-profile logging: diagnostics wires the logger; consumer compiles it out.
    logger_basenames = ("logger.cpp", "logger.h")
    diag_log_write_files = sorted(
        {
            rec["rel"]
            for rec in records
            if rec["rel"].rsplit("/", 1)[-1] not in logger_basenames
            and re.search(r"\bLogWrite\s*\(", projections[rec["rel"]]["diag"])
        }
    )
    diag_log_init_calls = sum(
        len(re.findall(r"\bLogInit\s*\(", projections[rec["rel"]]["diag"]))
        for rec in records
        if rec["rel"].rsplit("/", 1)[-1] not in logger_basenames
    )
    diag_rate_limited = any(re.search(r"\bLogWriteRateLimited\s*\(", projections[rec["rel"]]["diag"]) for rec in records)
    diag_verbose = any(re.search(r"\bLogSetVerbose\s*\(", projections[rec["rel"]]["diag"]) for rec in records)
    diag_log_catch = any(re.search(r"\bShouldLogCatch\s*\(", projections[rec["rel"]]["diag"]) for rec in records)
    diag_log_writes = all(tok in diag_all for tok in ("FlushFileBuffers", "FILE_APPEND_DATA", "GENERIC_WRITE", "CREATE_NEW"))
    results.check(
        diag_log_init_calls >= 1 and len(diag_log_write_files) >= 3 and diag_rate_limited and diag_verbose
        and diag_log_catch and diag_log_writes,
        f"diagnostics logging wired (LogInit calls={diag_log_init_calls}, LogWrite in {len(diag_log_write_files)} files, "
        f"rate-limited={diag_rate_limited}, verbose={diag_verbose}, LogCatch gating={diag_log_catch}, "
        f"log/INI write APIs present={diag_log_writes})",
        "diagnostics logging wiring incomplete (need LogInit call, LogWrite in >=3 non-logger files, "
        "LogWriteRateLimited, LogSetVerbose, ShouldLogCatch, FlushFileBuffers/FILE_APPEND_DATA/GENERIC_WRITE/CREATE_NEW)",
    )

    logger_h_consumer = project_for("logger.h", "consumer")
    required_noop_macros = ["LogInit", "LogShutdown", "LogSetVerbose", "LogIsVerbose", "LogWrite", "LogWriteRateLimited"]
    missing_noops = [name for name in required_noop_macros if not re.search(rf"#\s*define\s+{name}\s*\(", logger_h_consumer)]
    leaked_decls = re.findall(
        r"\b(?:void|bool)\s+(LogInit|LogShutdown|LogSetVerbose|LogIsVerbose|LogWrite|LogWriteRateLimited)\s*\(",
        logger_h_consumer,
    )
    results.check(
        not missing_noops and not leaked_decls,
        "consumer logger API compiles to no-op macros before formatting/locking (logger.h #else branch; no declarations)",
        "consumer logger.h no-op branch incomplete (missing macros: "
        + (", ".join(missing_noops) or "none")
        + "; leaked declarations: "
        + (", ".join(leaked_decls) or "none")
        + ")",
    )

    main_consumer = project_for("main.cpp", "consumer")
    main_leaks = [
        tok
        for tok in ("LogInit", "LogShutdown", "LogSetVerbose", "LoadOrCreateConfig", "CrimsonDesertAutoFishing.log",
                    "CrimsonDesertAutoFishing.ini", "WideToUtf8", "state::Configure", "ShouldLogCatch")
        if tok in main_consumer
    ]
    results.check(
        not main_leaks and "GetModuleFileNameW" in main_consumer,
        "consumer main.cpp builds no log/INI paths, never calls LogInit/LoadOrCreateConfig (all diagnostics-gated)",
        "consumer main.cpp leaks diagnostics-only symbols: " + (", ".join(main_leaks) or "(none)"),
    )

    consumer_all_no_logger_h = "\n".join(
        projections[rec["rel"]]["consumer"]
        for rec in records
        if not is_diag_only_tu(rec["rel"]) and rec["rel"].rsplit("/", 1)[-1] != "logger.h"
    )
    # Inspect every string literal that survives in the consumer projection.
    consumer_literals = re.findall(r'"((?:[^"\\]|\\.)*)"', consumer_all)
    forbidden_literal_substrings = [
        "crimsondesertautofishing.log", "crimsondesertautofishing.ini", "[autofishing]",
        "enabled", "skipstruggle", "catchdelayms", "watchdogtimeoutms", "logcatch", "verboselog",
    ]
    leaked_literals = sorted(
        {
            token
            for token in forbidden_literal_substrings
            for literal in consumer_literals
            if token in literal.lower()
        }
    )
    if "LogInit" in consumer_all_no_logger_h:
        leaked_literals.append("LogInit")
    results.check(
        not leaked_literals,
        "consumer TUs (config.*/logger.cpp excluded) contain no log/INI/config key string literals",
        "consumer TU string-literal leaks: " + (", ".join(leaked_literals) or "(none)"),
    )

    consumer_bookkeeping = ["ShouldLogCatch", "TryClaimCatchLog", "TryClaimEventInvalidLog", "state::Configure"]
    leaked_bookkeeping = [tok for tok in consumer_bookkeeping if tok in consumer_all]
    fixed_constants_ok = (
        re.search(r"kCatchDelayMsDefault\s*=\s*350\b", consumer_all) is not None
        and re.search(r"kWatchdogTimeoutMsDefault\s*=\s*15000\b", consumer_all) is not None
    )
    results.check(
        not leaked_bookkeeping and fixed_constants_ok,
        "consumer path has no logging bookkeeping and keeps fixed constants (kCatchDelayMsDefault = 350, kWatchdogTimeoutMsDefault = 15000)",
        "consumer profile issues: "
        + ("leaked logging bookkeeping: " + ", ".join(leaked_bookkeeping) + "; " if leaked_bookkeeping else "")
        + f"fixed constants present={fixed_constants_ok}",
    )

    # 12b. AF_DIAGNOSTICS compile-time gates present where the profiles diverge.
    gated_names = {
        rec["rel"].rsplit("/", 1)[-1] for rec in records if "#ifdef AF_DIAGNOSTICS" in rec["code"]
    }
    required_gated = {"logger.h", "state.h", "state.cpp", "hooks.cpp", "main.cpp", "version_guard.cpp"}
    missing_gates = sorted(required_gated - gated_names)
    results.check(
        not missing_gates,
        "AF_DIAGNOSTICS compile-time gates present (" + ", ".join(sorted(required_gated)) + ")",
        "missing #ifdef AF_DIAGNOSTICS gates in: " + (", ".join(missing_gates) or "(none)"),
    )

    # 12c. Zero-write evidence for consumer sources + read-only version guard.
    version_guard_consumer = project_for("version_guard.cpp", "consumer")
    readonly_open_ok = (
        re.search(r"CreateFileW\(\s*path\.c_str\(\)\s*,\s*GENERIC_READ\b", version_guard_consumer) is not None
        and "OPEN_EXISTING" in version_guard_consumer
        and "GENERIC_WRITE" not in version_guard_consumer
    )
    consumer_write_tokens = ("WriteFile", "FlushFileBuffers", "GENERIC_WRITE", "CREATE_NEW", "CREATE_ALWAYS",
                             "OPEN_ALWAYS", "FILE_APPEND_DATA", "DeleteFile", "MoveFile", "CopyFile",
                             "CreateDirectory", "WritePrivateProfile")
    consumer_write_hits = [tok for tok in consumer_write_tokens if tok in consumer_all]
    results.check(
        readonly_open_ok and not consumer_write_hits,
        "consumer TUs are write-free: version guard opens the EXE GENERIC_READ/OPEN_EXISTING; no write/create APIs",
        "consumer write-path evidence: read_only_open=" + str(readonly_open_ok)
        + ", write APIs: " + (", ".join(consumer_write_hits) or "none"),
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
            # Accept either the direct `if (!VerifyGameProfile(...)) return` gate
            # or the bounded-retry form (`bool guardOk = false; ... if (!guardOk) { ... return; }`).
            failure_gate = re.search(r"if\s*\(\s*!\s*(?:VerifyGameProfile\b|guardOk\b)", code)
            if failure_gate and "return" in code[verify_idx:install_idx]:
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

    # 13b. Silent-abort hardening (shared by both profiles): bounded guard retry
    # and bounded hook-install retry with full rollback + read-back verification.
    # A transient failure in the game process (file read contention during
    # launch, or a MinHook freeze/enable hiccup while other ASI mods install
    # their hooks) must not leave the mod permanently and silently inactive.
    hooks_consumer = project_for("hooks.cpp", "consumer")
    main_consumer_hardening = project_for("main.cpp", "consumer")
    hardening_hooks_ok = (
        re.search(r"kHookInstallMaxAttempts\s*=\s*(?:[2-9]|1\d)\b", hooks_consumer) is not None
        and "attempt <= kHookInstallMaxAttempts" in hooks_consumer
        and "InstallFishingHooksOnce" in hooks_consumer
        and "HooksPatched" in hooks_consumer
        and "RollbackHooks" in hooks_consumer
        and re.search(r"MH_EnableHook\s*\(\s*MH_ALL_HOOKS\s*\)", hooks_consumer) is not None
        and "Sleep(delay)" in hooks_consumer
        and "opcode != 0xE9" in hooks_consumer
        and "opcode != 0xEB" in hooks_consumer
        and re.search(r"constexpr\s+DWORD\s+kHookInstallRetryDelaysMs\[\]", hooks_consumer) is not None
    )
    hardening_guard_ok = (
        re.search(r"kGuardMaxAttempts\s*=\s*(?:[2-9]|1\d)\b", main_consumer_hardening) is not None
        and "attempt <= kGuardMaxAttempts" in main_consumer_hardening
        and "Sleep(kGuardRetryDelayMs)" in main_consumer_hardening
        and re.search(r"VerifyGameProfile\s*\(\s*exePath\s*,\s*gameBase\s*\)", main_consumer_hardening)
        is not None
    )
    results.check(
        hardening_hooks_ok and hardening_guard_ok,
        "silent-abort hardening in consumer path (bounded guard retry kGuardMaxAttempts, bounded install retry "
        "kHookInstallMaxAttempts with rollback, read-back E9/EB verification)",
        "hardening missing/incomplete: hooks=" + str(hardening_hooks_ok) + " guard=" + str(hardening_guard_ok),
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

    # 16. State arm/reset wiring in the consumer path; Configure is diagnostics-only.
    arm_calls = len(re.findall(r"\bstate::Arm\s*\(", consumer_all))
    reset_calls = len(re.findall(r"\bstate::Reset\s*\(", consumer_all))
    configure_consumer = len(re.findall(r"\bstate::Configure\s*\(", consumer_all))
    configure_diag = len(re.findall(r"\bstate::Configure\s*\(", diag_all))
    mark_sent_calls = len(re.findall(r"\bstate::MarkEventSent\s*\(", consumer_all))
    force_calls = len(re.findall(r"\bstate::IsForceReady\s*\(", consumer_all))
    results.check(
        arm_calls >= 1 and reset_calls >= 1 and configure_consumer == 0 and configure_diag >= 1
        and mark_sent_calls >= 1 and force_calls >= 1,
        f"state wiring split (consumer: Arm={arm_calls}, Reset={reset_calls}, MarkEventSent={mark_sent_calls}, "
        f"IsForceReady={force_calls}, Configure={configure_consumer}; diagnostics: Configure={configure_diag})",
        f"state wiring incomplete (consumer: Arm={arm_calls}, Reset={reset_calls}, MarkEventSent={mark_sent_calls}, "
        f"IsForceReady={force_calls}, Configure={configure_consumer}; diagnostics: Configure={configure_diag})",
    )

    # 16b. Reset-race fix: the game ticks other state handlers alongside an
    # active CATCH_ING catch (observed DEFAULT/LURE_WAIT_NPC every ~14 ms), so
    # all 10 state-handler detours use the CATCH_ING liveness-gated reset.
    state_h_text = project_for("state.h", "consumer")
    state_cpp_text = project_for("state.cpp", "consumer")
    reset_names = ("HookSet", "GetStart", "ControlWait", "Cancel", "Casting", "LureWait", "Default",
                   "GetStart2", "BigGetStart2", "LureWaitNpc")
    hooks_live_ok = (
        re.search(r"#define\s+AF_RESET_HANDLER\b", hooks_consumer) is not None
        and "state::ResetFromHandler(REASON, p1, p2)" in hooks_consumer
        and all(re.search(rf"AF_RESET_HANDLER\s*\(\s*{name}\s*,", hooks_consumer) is not None
                for name in reset_names)
        and "state::NoteCatchIngTick()" in hooks_consumer
        and "state::Reset(\"CATCH_ING_STATE2\")" in hooks_consumer
        and "AF_QUIET_RESET_HANDLER" not in hooks_consumer
    )
    state_live_ok = (
        re.search(r"kCatchLiveWindowMs\s*=\s*250\b", state_h_text) is not None
        and re.search(r"void\s+NoteCatchIngTick\s*\(\s*\)", state_cpp_text) is not None
        and re.search(r"void\s+ResetFromHandler\s*\(\s*const\s+char\s*\*\s*reason\s*,\s*void\s*\*\s*p1\s*,\s*void\s*\*\s*p2\s*\)",
                      state_cpp_text) is not None
        and "g_lastCatchIngTickMs" in state_cpp_text
        and re.search(r"\(now - lastTick\)\s*<=\s*kCatchLiveWindowMs", state_cpp_text) is not None
        and re.search(r"g_lastCatchIngTickMs\.store\s*\(", state_cpp_text) is not None
    )
    results.check(
        hooks_live_ok and state_live_ok,
        "reset-liveness fix present (all 10 state handlers -> ResetFromHandler; NoteCatchIngTick on every "
        "CATCH_ING call; kCatchLiveWindowMs=250; CATCH_ING flag==2 resets directly)",
        "reset-liveness fix incomplete: hooks=" + str(hooks_live_ok) + " state=" + str(state_live_ok),
    )

    # 16c. Diagnostics-only probe logging (ARM/clamp probes) absent from consumer strings.
    diag_probe_strings = [
        "PROBE: CATCH_ING armed flag=%d p1=0x%llX p2=0x%llX",
        "PROBE: GET_RESULT armed=1 orig=%u ready=%d elapsed=%llums",
        "PROBE: CHECK_SUCCESS armed=1 orig=%u ready=%d elapsed=%llums",
        "PROBE: PULL_CHECK armed=1 ready=%d elapsed=%llums eventSent=%d p2=%d p3=%d",
        "RESET ignored: %s (CATCH_ING live %llums p1=0x%llX p2=0x%llX)",
    ]
    diag_all_text = diag_all
    probe_diag_ok = all(s in diag_all_text for s in diag_probe_strings)
    probe_consumer_leaks = [s for s in diag_probe_strings if s in consumer_all]
    results.check(
        probe_diag_ok and not probe_consumer_leaks,
        "diagnostics-only probes present in diagnostics projection and gated out of consumer projection",
        "probe logging issue: missing_in_diag="
        + str([s for s in diag_probe_strings if s not in diag_all_text])
        + " leaked_to_consumer=" + str(probe_consumer_leaks),
    )

    # 17. Dual-profile build script structure (consumer excludes config/logger; diagnostics includes them).
    build_bat_path = REPO_ROOT / "scripts" / "build-mod.bat"
    build_script_problems: list[str] = []
    bat_text = ""
    if not build_bat_path.is_file():
        build_script_problems.append("scripts/build-mod.bat missing")
    else:
        bat_text = build_bat_path.read_text(encoding="utf-8", errors="replace")
        commands = join_bat_commands(bat_text)
        lowered = [c.lower() for c in commands]
        cl_commands = [c for c, low in zip(commands, lowered) if low.startswith("cl ")]
        link_commands = [c for c, low in zip(commands, lowered) if low.startswith("link ")]
        copy_commands = [c for c, low in zip(commands, lowered) if low.startswith("copy ")]

        shared_sources = ("src\\hooks.cpp", "src\\main.cpp", "src\\state.cpp", "src\\targets.cpp", "src\\version_guard.cpp")
        consumer_compile = next((c for c in cl_commands if "src\\main.cpp" in c and "src\\config.cpp" not in c), None)
        diag_compile = next((c for c in cl_commands if "src\\config.cpp" in c and "src\\logger.cpp" in c), None)
        if consumer_compile is None:
            build_script_problems.append("consumer cl compile command not found")
        else:
            for src_name in shared_sources:
                if src_name not in consumer_compile:
                    build_script_problems.append(f"consumer compile missing {src_name}")
            if "src\\config.cpp" in consumer_compile or "src\\logger.cpp" in consumer_compile:
                build_script_problems.append("consumer compile includes config.cpp/logger.cpp")
            if "/DAF_DIAGNOSTICS" in consumer_compile:
                build_script_problems.append("consumer compile defines /DAF_DIAGNOSTICS")
        if diag_compile is None:
            build_script_problems.append("diagnostics cl compile command (config.cpp + logger.cpp) not found")
        else:
            if "/DAF_DIAGNOSTICS" not in diag_compile:
                build_script_problems.append("diagnostics compile missing /DAF_DIAGNOSTICS")
            for src_name in shared_sources:
                if src_name not in diag_compile:
                    build_script_problems.append(f"diagnostics compile missing {src_name}")

        consumer_link = next((c for c in link_commands if "OUT_CONSUMER" in c), None)
        diag_link = next((c for c in link_commands if "OUT_DIAG" in c), None)
        if consumer_link is None:
            build_script_problems.append("consumer link command not found")
        else:
            if "config.obj" in consumer_link or "logger.obj" in consumer_link:
                build_script_problems.append("consumer link includes config.obj/logger.obj")
            if "/OPT:REF" not in consumer_link or "/OPT:ICF" not in consumer_link:
                build_script_problems.append("consumer link missing /OPT:REF /OPT:ICF")
        if diag_link is None:
            build_script_problems.append("diagnostics link command not found")
        else:
            if "config.obj" not in diag_link or "logger.obj" not in diag_link:
                build_script_problems.append("diagnostics link missing config.obj/logger.obj")
            if "/OPT:REF" not in diag_link or "/OPT:ICF" not in diag_link:
                build_script_problems.append("diagnostics link missing /OPT:REF /OPT:ICF")

        if not any("dist\\CrimsonDesertAutoFishing.asi" in c and "dist\\diagnostics" not in c for c in copy_commands):
            build_script_problems.append("no copy of consumer ASI to dist\\CrimsonDesertAutoFishing.asi")
        if not any("dist\\diagnostics\\CrimsonDesertAutoFishing.asi" in c for c in copy_commands):
            build_script_problems.append("no copy of diagnostics ASI to dist\\diagnostics\\")
        if not any(
            "config\\CrimsonDesertAutoFishing.ini" in c and "dist\\diagnostics\\CrimsonDesertAutoFishing.ini" in c
            for c in copy_commands
        ):
            build_script_problems.append("no copy of diagnostics INI to dist\\diagnostics\\")
        if any("dist\\CrimsonDesertAutoFishing.ini" in c and "dist\\diagnostics" not in c for c in copy_commands):
            build_script_problems.append("build script copies an INI for the consumer profile")

        if "vswhere.exe" not in bat_text or "VCVARS64" not in bat_text:
            build_script_problems.append("MSVC discovery lacks vswhere.exe/VCVARS64 logic")
        if "E:\\Program Files\\Microsoft Visual Studio" in bat_text:
            build_script_problems.append("hard-coded Visual Studio path present in build script")

    results.check(
        not build_script_problems,
        "dual-profile build script: consumer cl/link exclude config+logger (no /DAF_DIAGNOSTICS), diagnostics include them, "
        "/OPT:REF+/OPT:ICF, consumer INI not packaged, machine-agnostic MSVC discovery",
        "build script problems: " + "; ".join(build_script_problems),
    )

    if results.failed == 0:
        print(f"== RESULT: PASS ({results.passed} passed) ==")
        return 0

    print(f"== RESULT: FAIL ({results.failed} failed, {results.passed} passed) ==")
    return 1


if __name__ == "__main__":
    sys.exit(main())
