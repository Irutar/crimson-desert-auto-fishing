#!/usr/bin/env python3
"""Focused runtime no-file check for the consumer ASI (zero-log, zero-config).

Loads dist\\CrimsonDesertAutoFishing.asi inside a separate Python process from an
isolated scratch directory under build\\consumer_runtime_check, calls its
InitializeASI export (letting the DllMain worker run too), waits ~1.5 s, then
asserts the scratch directory is unchanged: no log file, no INI, no new or
modified file next to the ASI.

In a non-game host the version guard refuses harmlessly (fail closed: the host
module is not CrimsonDesert.exe at 0x140000000), so hooks are never installed.
The consumer profile has no logger/config compiled in, so it must not create
any file. The ASI is only loaded inside the short-lived child test process.

Usage:
    python tests/check_consumer_runtime.py [--asi PATH] [--wait SECONDS] [--keep]

Exit code: 0 if the child loaded the ASI and created/modified zero files,
1 otherwise.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import struct
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ASI = REPO_ROOT / "dist" / "CrimsonDesertAutoFishing.asi"
SCRATCH_DIR = REPO_ROOT / "build" / "consumer_runtime_check"

CHILD_SCRIPT = """\
import ctypes
import sys
import time


def main():
    asi_path = sys.argv[1]
    wait_s = float(sys.argv[2])
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LoadLibraryW.argtypes = [ctypes.c_wchar_p]
    kernel32.LoadLibraryW.restype = ctypes.c_void_p
    module = kernel32.LoadLibraryW(asi_path)
    if not module:
        print("child: LoadLibraryW failed win32_error=%d" % ctypes.get_last_error())
        return 3
    kernel32.GetProcAddress.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    kernel32.GetProcAddress.restype = ctypes.c_void_p
    proc = kernel32.GetProcAddress(module, b"InitializeASI")
    if not proc:
        print("child: InitializeASI export missing")
        return 4
    init = ctypes.WINFUNCTYPE(None)(proc)
    init()
    init()  # idempotent: must not start a second worker
    time.sleep(wait_s)  # let the DllMain worker finish (Sleep(200) + guard refusal)
    print("child: loaded InitializeASI=yes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
"""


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


def snapshot(directory: Path) -> dict[str, tuple[int, str]]:
    result: dict[str, tuple[int, str]] = {}
    for path in sorted(directory.rglob("*")):
        rel = path.relative_to(directory).as_posix()
        if path.is_dir():
            result[rel + "/"] = (0, "")
        else:
            data = path.read_bytes()
            result[rel] = (len(data), hashlib.sha256(data).hexdigest())
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Runtime no-file check for the consumer CrimsonDesertAutoFishing.asi")
    parser.add_argument("--asi", default=str(DEFAULT_ASI), help=f"consumer ASI path (default: {DEFAULT_ASI})")
    parser.add_argument("--wait", type=float, default=1.5, help="seconds the child host waits after loading (default 1.5)")
    parser.add_argument("--keep", action="store_true", help="keep the scratch directory for inspection")
    args = parser.parse_args()

    results = Results()
    print("== Crimson Desert Auto-Fishing consumer runtime no-file check ==")
    asi_src = Path(args.asi)
    print(f"Target : {asi_src}")
    print(f"Scratch: {SCRATCH_DIR}")

    def finish() -> int:
        if results.failed == 0:
            print(f"== RESULT: PASS ({results.passed} passed) ==")
            return 0
        print(f"== RESULT: FAIL ({results.failed} failed, {results.passed} passed) ==")
        return 1

    if not results.check(asi_src.is_file(), f"consumer ASI exists: {asi_src}", f"consumer ASI not found: {asi_src}"):
        return finish()
    if not results.check(struct.calcsize("P") == 8, "64-bit Python host", "64-bit Python is required to load the x64 ASI"):
        return finish()
    if not results.check(sys.platform == "win32", "Windows host", "Windows host required"):
        return finish()

    if SCRATCH_DIR.exists():
        shutil.rmtree(SCRATCH_DIR)
    SCRATCH_DIR.mkdir(parents=True)
    asi_copy = SCRATCH_DIR / "CrimsonDesertAutoFishing.asi"
    shutil.copy2(asi_src, asi_copy)
    child_script = SCRATCH_DIR / "child_host.py"
    child_script.write_text(CHILD_SCRIPT, encoding="utf-8")

    before = snapshot(SCRATCH_DIR)

    child_stdout = ""
    child_stderr = ""
    child_exit = -1
    try:
        completed = subprocess.run(
            [sys.executable, "-B", str(child_script), str(asi_copy), str(args.wait)],
            cwd=str(SCRATCH_DIR),
            capture_output=True,
            text=True,
            timeout=30,
        )
        child_exit = completed.returncode
        child_stdout = completed.stdout
        child_stderr = completed.stderr
    except subprocess.TimeoutExpired:
        results.fail("child host process timed out")

    if child_exit == 0 and "child: loaded InitializeASI=yes" in child_stdout:
        results.ok(f"separate Python host process loaded the consumer ASI and called InitializeASI twice (exit {child_exit})")
    else:
        results.fail(
            f"child host failed (exit {child_exit}): stdout={child_stdout!r} stderr={child_stderr!r}"
        )

    after = snapshot(SCRATCH_DIR)
    new_entries = sorted(set(after) - set(before))
    removed_entries = sorted(set(before) - set(after))
    modified_entries = sorted(k for k in before if k in after and before[k] != after[k])

    results.check(
        not new_entries,
        "zero files created next to the ASI (no .log, no .ini, no other file)",
        "unexpected new files created in the scratch directory: " + ", ".join(new_entries),
    )
    results.check(
        not modified_entries and not removed_entries,
        "no existing file modified or removed",
        "files modified/removed: " + ", ".join(modified_entries + removed_entries),
    )
    log_or_ini = sorted(p.name for p in SCRATCH_DIR.rglob("*") if p.is_file() and p.suffix.lower() in (".log", ".ini"))
    results.check(
        not log_or_ini,
        "no CrimsonDesertAutoFishing.log / CrimsonDesertAutoFishing.ini exists next to the ASI",
        "log/INI files found next to the ASI: " + ", ".join(log_or_ini),
    )

    if args.keep:
        print(f"[INFO] scratch directory kept: {SCRATCH_DIR}")
    else:
        shutil.rmtree(SCRATCH_DIR, ignore_errors=True)

    return finish()


if __name__ == "__main__":
    sys.exit(main())
