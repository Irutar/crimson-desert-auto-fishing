#!/usr/bin/env python3
"""Extract CI release notes and Nexus changelog from repository docs.

Writes two files into --out-dir:

  github-release-notes.md
      Everything in docs/releases/<version>.md before the
      "## Nexus Mods page copy..." heading (the rest is BBCode meant for the
      Nexus page, not the GitHub release body), with any static "## Checksums"
      section removed and replaced by a "## Checksums" table generated from the
      exact ASI and release artifacts that are being published (sizes and
      SHA-256). Trimmed, UTF-8 without BOM, LF.

  nexus-changelog.txt
      The "## <version>" section of CHANGELOG.md up to the next "## " heading
      (heading included). Trimmed, LF, must be 1..65535 characters.

Fail-closed: any missing file, heading, version section, release asset, empty
result, unexpected release-directory entry or oversized changelog exits
non-zero with a clear error message.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

NEXUS_CHANGELOG_LIMIT = 65535
NEXUS_PAGE_HEADING_RE = re.compile(r"^##\s+Nexus Mods page copy\b")
CHECKSUMS_HEADING_RE = re.compile(r"^##\s+Checksums(?:\s|$)")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")


class ReleaseNotesError(Exception):
    """Fatal extraction error (fail-closed)."""


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def read_text(path: Path, label: str) -> str:
    if not path.is_file():
        raise ReleaseNotesError(f"{label} not found: {path}")
    try:
        return normalize_newlines(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError as exc:
        raise ReleaseNotesError(f"{label} is not valid UTF-8: {path} ({exc})") from exc
    except OSError as exc:
        raise ReleaseNotesError(f"cannot read {label} {path}: {exc}") from exc


def extract_github_release_notes(release_notes: str) -> str:
    lines = release_notes.split("\n")
    heading_index = None
    for index, line in enumerate(lines):
        if NEXUS_PAGE_HEADING_RE.match(line):
            heading_index = index
            break
    if heading_index is None:
        raise ReleaseNotesError(
            "release notes are missing the '## Nexus Mods page copy' heading that separates "
            "the GitHub release body from the Nexus page copy"
        )
    body = "\n".join(lines[:heading_index]).rstrip()
    if not body.strip():
        raise ReleaseNotesError("release notes before the '## Nexus Mods page copy' heading are empty")
    return body + "\n"


def extract_nexus_changelog(changelog: str, version: str) -> str:
    lines = changelog.split("\n")
    heading_re = re.compile(r"^##\s+" + re.escape(version) + r"(?:\s|$)")
    start = None
    for index, line in enumerate(lines):
        if heading_re.match(line):
            start = index
            break
    if start is None:
        raise ReleaseNotesError(f"CHANGELOG.md has no '## {version}' section")
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if lines[index].startswith("## "):
            end = index
            break
    section = "\n".join(lines[start:end]).strip()
    if not section:
        raise ReleaseNotesError(f"CHANGELOG.md '## {version}' section is empty")
    if len(section) > NEXUS_CHANGELOG_LIMIT:
        raise ReleaseNotesError(
            f"Nexus changelog for {version} is {len(section)} characters; "
            f"the Nexus limit is {NEXUS_CHANGELOG_LIMIT}"
        )
    return section + "\n"


def strip_checksums_section(body: str) -> str:
    """Remove every '## Checksums' section (heading up to the next '## ')."""
    lines = body.split("\n")
    kept: list[str] = []
    index = 0
    while index < len(lines):
        if CHECKSUMS_HEADING_RE.match(lines[index]):
            index += 1
            while index < len(lines) and not lines[index].startswith("## "):
                index += 1
            continue
        kept.append(lines[index])
        index += 1
    return "\n".join(kept).rstrip()


def sha256_upper(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def build_checksums_section(version: str, asi_path: Path, release_dir: Path) -> str:
    if not asi_path.is_file():
        raise ReleaseNotesError(f"consumer ASI not found: {asi_path}")
    if asi_path.stat().st_size <= 0:
        raise ReleaseNotesError(f"consumer ASI is empty: {asi_path}")

    dmm_zip = f"CrimsonDesertAutoFishing-{version}-DMM.zip"
    manual_zip = f"CrimsonDesertAutoFishing-{version}.zip"
    dmm_sha = dmm_zip + ".sha256"
    manual_sha = manual_zip + ".sha256"
    manifest = f"{version}.sha256.json"
    expected_names = [dmm_zip, manual_zip, dmm_sha, manual_sha, manifest]

    if not release_dir.is_dir():
        raise ReleaseNotesError(f"release directory not found: {release_dir}")

    actual_names = sorted(entry.name for entry in release_dir.iterdir())
    missing = [name for name in expected_names if name not in actual_names]
    unexpected = [name for name in actual_names if name not in expected_names]
    if missing:
        raise ReleaseNotesError(
            f"release directory is missing expected file(s) for {version}: {', '.join(missing)}"
        )
    if unexpected:
        raise ReleaseNotesError(
            f"release directory contains unexpected entr{'y' if len(unexpected) == 1 else 'ies'}: "
            f"{', '.join(unexpected)}"
        )

    rows = [
        (f"`CrimsonDesertAutoFishing.asi` (consumer, in both archives)", asi_path),
        (f"`{dmm_zip}`", release_dir / dmm_zip),
        (f"`{manual_zip}`", release_dir / manual_zip),
        (f"`{dmm_sha}`", release_dir / dmm_sha),
        (f"`{manual_sha}`", release_dir / manual_sha),
        (f"`{manifest}`", release_dir / manifest),
    ]

    table_lines = [
        "## Checksums",
        "",
        "Generated by the release workflow from the exact uploaded artifacts "
        f"(the same values are in `{manifest}` and the `.zip.sha256` sidecars).",
        "",
        "| File | Size | SHA-256 |",
        "| --- | --- | --- |",
    ]
    for label, path in rows:
        if not path.is_file():
            raise ReleaseNotesError(f"release asset not found: {path}")
        size = path.stat().st_size
        if size <= 0:
            raise ReleaseNotesError(f"release asset is empty: {path}")
        table_lines.append(f"| {label} | {size:,} B | `{sha256_upper(path)}` |")
    return "\n".join(table_lines)


def write_utf8_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def run(
    version: str,
    notes_source: Path,
    changelog_source: Path,
    asi_path: Path,
    release_dir: Path,
    out_dir: Path,
) -> None:
    if not VERSION_RE.match(version):
        raise ReleaseNotesError(f"version is not X.Y.Z: '{version}'")

    release_notes = read_text(notes_source, "release notes source")
    body = extract_github_release_notes(release_notes)
    body = strip_checksums_section(body)
    if not body.strip():
        raise ReleaseNotesError("release notes body is empty after removing the Checksums section")
    checksums = build_checksums_section(version, asi_path, release_dir)
    github_notes = body.rstrip() + "\n\n" + checksums + "\n"

    changelog = read_text(changelog_source, "changelog source")
    nexus_changelog = extract_nexus_changelog(changelog, version)

    write_utf8_lf(out_dir / "github-release-notes.md", github_notes)
    write_utf8_lf(out_dir / "nexus-changelog.txt", nexus_changelog)

    print(
        f"[PASS] github-release-notes.md: {len(github_notes)} chars "
        f"(generated Checksums section from {len(checksums)} chars of hashes)"
    )
    print(
        f"[PASS] nexus-changelog.txt: {len(nexus_changelog)} chars (limit {NEXUS_CHANGELOG_LIMIT})"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract GitHub release notes and Nexus changelog for a release version."
    )
    parser.add_argument("--version", required=True, help="mod version X.Y.Z (must match CHANGELOG.md)")
    parser.add_argument("--notes-source", required=True, help="docs/releases/<version>.md path")
    parser.add_argument("--changelog-source", required=True, help="CHANGELOG.md path")
    parser.add_argument("--asi", required=True, help="built consumer dist/CrimsonDesertAutoFishing.asi path")
    parser.add_argument("--release-dir", required=True, help="dist/release directory with the packaged assets")
    parser.add_argument("--out-dir", required=True, help="output directory (e.g. build/ci)")
    args = parser.parse_args(argv)

    try:
        run(
            args.version,
            Path(args.notes_source),
            Path(args.changelog_source),
            Path(args.asi),
            Path(args.release_dir),
            Path(args.out_dir),
        )
    except ReleaseNotesError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        print("RESULT: FAIL", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"[FAIL] I/O error: {exc}", file=sys.stderr)
        print("RESULT: FAIL", file=sys.stderr)
        return 1

    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
