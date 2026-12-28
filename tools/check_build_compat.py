#!/usr/bin/env python3
"""Compatibility check for CrimsonDesertAutoFishing.asi against a game executable.

Verifies that a CrimsonDesert.exe matches the exact executable profile the mod
was built for (Crimson Desert 2.07.03 / EXE 1.0.0.4090):
  * file size and SHA-256
  * PE machine, ImageBase, TimeDateStamp and SizeOfImage
  * the 16-byte prologue of every verified hook/call target RVA

Usage:
    python tools/check_build_compat.py [path\\to\\CrimsonDesert.exe]

Exit code: 0 = PASS (all checks), 1 = FAIL (any mismatch).

When adding support for a new game build, keep TARGETS in sync with
src/common.h (rva namespace), src/targets.cpp (kVerifiedTargets) and the hook
table in src/hooks.cpp (kHookSpecs).
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

try:
    import pefile
except ImportError:
    print("FAIL: Python package 'pefile' is required (pip install pefile)")
    sys.exit(1)

DEFAULT_EXE = Path(r"C:\SteamLibrary\steamapps\common\Crimson Desert\bin64\CrimsonDesert.exe")

PROFILE_NAME = "Crimson Desert 2.07.03 / EXE 1.0.0.4090"
EXPECTED_SIZE = 326_183_832
EXPECTED_SHA256 = "0B51531CCD56E3699C6AEE3101171CA3379A506ED5857308C35D35FB7859FE1E"
EXPECTED_MACHINE = 0x8664  # IMAGE_FILE_MACHINE_AMD64
EXPECTED_IMAGE_BASE = 0x140000000
EXPECTED_TIMESTAMP = 0x6B2386B5
EXPECTED_SIZE_OF_IMAGE = 0x13C1F000
PROLOGUE_LENGTH = 16
IMAGE_SCN_MEM_EXECUTE = 0x20000000

# (name, RVA, expected 16-byte prologue hex) - same order as kVerifiedTargets.
TARGETS = [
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


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest().upper()


def find_section(pe: pefile.PE, rva: int):
    for section in pe.sections:
        start = section.VirtualAddress
        end = start + max(section.Misc_VirtualSize, section.SizeOfRawData)
        if start <= rva < end:
            return section
    return None


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check a CrimsonDesert.exe against the Crimson Desert Auto-Fishing supported profile."
    )
    parser.add_argument(
        "exe",
        nargs="?",
        default=str(DEFAULT_EXE),
        help=f"path to CrimsonDesert.exe (default: {DEFAULT_EXE})",
    )
    args = parser.parse_args()

    exe_path = Path(args.exe)
    results = Results()

    print("== Crimson Desert Auto-Fishing compatibility check ==")
    print(f"Profile: {PROFILE_NAME}")
    print(f"Target : {exe_path}")

    if not results.check(exe_path.is_file(), "file exists", f"file not found: {exe_path}"):
        print(f"== RESULT: FAIL ({results.failed} failed) ==")
        return 1

    actual_size = exe_path.stat().st_size
    results.check(
        actual_size == EXPECTED_SIZE,
        f"size {actual_size:,} bytes",
        f"size {actual_size:,} bytes != expected {EXPECTED_SIZE:,} bytes",
    )

    actual_sha256 = sha256_file(exe_path)
    results.check(
        actual_sha256 == EXPECTED_SHA256,
        f"SHA-256 {actual_sha256}",
        f"SHA-256 {actual_sha256} != expected {EXPECTED_SHA256}",
    )

    try:
        pe = pefile.PE(str(exe_path), fast_load=True)
    except pefile.PEFormatError as exc:
        results.fail(f"cannot parse PE headers: {exc}")
        print(f"== RESULT: FAIL ({results.failed} failed) ==")
        return 1

    try:
        results.check(
            pe.FILE_HEADER.Machine == EXPECTED_MACHINE,
            f"PE machine AMD64 (0x{pe.FILE_HEADER.Machine:04X})",
            f"PE machine 0x{pe.FILE_HEADER.Machine:04X} != expected 0x{EXPECTED_MACHINE:04X} (AMD64)",
        )
        results.check(
            pe.OPTIONAL_HEADER.ImageBase == EXPECTED_IMAGE_BASE,
            f"PE ImageBase 0x{pe.OPTIONAL_HEADER.ImageBase:X}",
            f"PE ImageBase 0x{pe.OPTIONAL_HEADER.ImageBase:X} != expected 0x{EXPECTED_IMAGE_BASE:X}",
        )
        results.check(
            pe.FILE_HEADER.TimeDateStamp == EXPECTED_TIMESTAMP,
            f"PE TimeDateStamp 0x{pe.FILE_HEADER.TimeDateStamp:08X}",
            f"PE TimeDateStamp 0x{pe.FILE_HEADER.TimeDateStamp:08X} != expected 0x{EXPECTED_TIMESTAMP:08X}",
        )
        results.check(
            pe.OPTIONAL_HEADER.SizeOfImage == EXPECTED_SIZE_OF_IMAGE,
            f"PE SizeOfImage 0x{pe.OPTIONAL_HEADER.SizeOfImage:X}",
            f"PE SizeOfImage 0x{pe.OPTIONAL_HEADER.SizeOfImage:X} != expected 0x{EXPECTED_SIZE_OF_IMAGE:X}",
        )

        prologue_ok = 0
        with exe_path.open("rb") as handle:
            for name, rva, expected_hex in TARGETS:
                expected = bytes.fromhex(expected_hex)
                if len(expected) != PROLOGUE_LENGTH:
                    results.fail(f"{name} @ RVA 0x{rva:X}: bad expected prologue length in checker table")
                    continue

                section = find_section(pe, rva)
                if section is None:
                    results.fail(f"{name} @ RVA 0x{rva:X}: RVA is outside all PE sections")
                    continue
                if not (section.Characteristics & IMAGE_SCN_MEM_EXECUTE):
                    section_name = section.Name.rstrip(b"\x00").decode("ascii", "replace")
                    results.fail(
                        f"{name} @ RVA 0x{rva:X}: RVA is not in an executable section ({section_name})"
                    )
                    continue
                if rva + PROLOGUE_LENGTH > pe.OPTIONAL_HEADER.SizeOfImage:
                    results.fail(f"{name} @ RVA 0x{rva:X}: prologue extends past SizeOfImage")
                    continue

                try:
                    offset = pe.get_offset_from_rva(rva)
                except pefile.PEFormatError as exc:
                    results.fail(f"{name} @ RVA 0x{rva:X}: cannot map RVA to file offset ({exc})")
                    continue

                handle.seek(offset)
                actual = handle.read(PROLOGUE_LENGTH)
                if actual == expected:
                    prologue_ok += 1
                    results.ok(f"{name} @ RVA 0x{rva:X} prologue {actual.hex()}")
                else:
                    results.fail(
                        f"{name} @ RVA 0x{rva:X} prologue mismatch: expected {expected.hex()}, got {actual.hex()}"
                    )

        if prologue_ok == len(TARGETS):
            print(f"[INFO] {prologue_ok}/{len(TARGETS)} target prologues match")
    finally:
        pe.close()

    if results.failed == 0:
        print(f"== RESULT: PASS ({results.passed} checks) - executable matches {PROFILE_NAME} ==")
        return 0

    print(f"== RESULT: FAIL ({results.failed} failed, {results.passed} passed) ==")
    return 1


if __name__ == "__main__":
    sys.exit(main())
