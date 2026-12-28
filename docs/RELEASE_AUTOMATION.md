# Release Automation — GitHub Actions (Option B)

**Status:** adopted 2026-12-29 (user decision, Option B). Applies to future
game-build releases (`v<game-build>`, e.g. `v2.08.01`); the v2.07.03 release
itself was published manually before this automation existed.
**Policy:** [`security/SECURITY_POLICY.md`](security/SECURITY_POLICY.md) §13
("Approved GitHub Actions release workflow") — the only sanctioned automated
outbound channel.
**Workflow:** `.github/workflows/release.yml`.

## Overview

| Trigger | What runs | Secrets / egress |
| --- | --- | --- |
| Push of tag `v*` (`refs/tags/v*`; tag must match `^v(\d+\.\d+\.\d+)$`) | `build` job (both profiles on `windows-2025` → checks → package both consumer archives → extract release notes/changelog → upload artifacts) → `publish` job (GitHub Release with notes + 5 assets → Nexus Mods file-version upload for mod `5297`: DMM `8741049`, manual `8741064`) | `GITHUB_TOKEN` (workflow default `contents: read`; `contents: write` only in `publish`); environment `nexus-release` secret `NEXUS_API_KEY` only in `publish`'s two Nexus steps |
| Manual `workflow_dispatch` (Actions tab) | **build-only dry run:** `build` job only (version resolved from `src/common.h`; build + checks + package + helper tests + artifacts), **no `publish` job** | none — no environment, no secret, no GitHub Release, no Nexus upload |

- **Triggers/guards:** `push` tags `['v*']` + `workflow_dispatch`; workflow
  default `permissions: contents: read`; `concurrency` group
  `release-${{ github.ref }}` with `cancel-in-progress: false`. The build job
  resolves and validates the version (`GITHUB_REF_NAME` = `vX.Y.Z` on tag
  push; `kModVersion` from `src/common.h` on dispatch; both must agree) and on
  tag push requires the tagged commit to be an ancestor of `origin/main`.
- **Pinned supply chain (policy §13):** the workflow and **every** action it
  calls are pinned to full 40-hex commit SHAs (no floating `@vN`/`@main`).
  Any workflow or pin change is release-gated content and must be reviewed and
  approved like source code.
- **Least privilege (policy §13):** workflow default `permissions:
  contents: read`; `contents: write` only in the job that publishes the GitHub
  Release/assets; the Nexus secret is exposed only to the upload step.
- **Fail closed (policy §13):** the publish jobs run only after build, checks,
  and packaging succeed on the tagged commit; the tag must match `kModVersion`;
  packaging pins the consumer artifact hash and archive entry sets exactly as
  for a manual release. Any mismatch stops the run before release/upload.
- **No untrusted input in shell (policy §13):** the workflow builds only the
  tagged commit of this repository; no PR/fork/issue text reaches the
  secret-bearing job; the secret is passed via environment/action input and is
  never echoed or logged.
- **Egress scope (policy §13):** GitHub API (release/assets for this
  repository) and Nexus Mods upload endpoints only; no telemetry, no other
  upload target, no untrusted scripts fetched at runtime.

## Workflow files

- `.github/workflows/release.yml` — workflow **Release** (`push` tags `v*` +
  `workflow_dispatch`); jobs `build` and `publish`.
- `tools/extract_release_notes.py` — required args `--version <v>
  --notes-source docs/releases/<v>.md --changelog-source CHANGELOG.md --asi
  dist\CrimsonDesertAutoFishing.asi --release-dir dist\release --out-dir
  build/ci`. It (a) cuts the release notes before the `## Nexus Mods page
  copy…` heading; (b) strips any static `## Checksums` section(s) from the
  notes; (c) validates the built ASI (exists, non-empty) and `dist\release`
  (exactly the five expected files for `<v>`: DMM ZIP, manual ZIP, both
  `.zip.sha256` sidecars, `<v>.sha256.json`; each non-empty) — any
  missing/unexpected/zero-size entry fails closed; (d) appends a generated
  `## Checksums` section computed from the actual files on disk: a table with
  the consumer ASI row first (in both archives), then the five release files
  in the order above — comma-grouped size + ` B`, uppercase SHA-256 hex (same
  values as the `.sha256` sidecars/manifest). Output `github-release-notes.md`:
  UTF-8 no BOM, LF, single trailing newline. Also writes `nexus-changelog.txt`
  (the `## <v>` section of `CHANGELOG.md` up to the next `## ` heading, heading
  included; trimmed, LF, 1..65,535 chars); fails closed on missing
  files/headings, empty output, bad version, or oversized changelog.
- `tests/test_extract_release_notes.py` — focused helper tests (35 assertions:
  happy path reads the real repo 2.07.03 ASI + `dist\release` files read-only
  and checks every generated row; edge cases: missing/empty ASI, missing/
  unexpected/zero-size release asset, missing release dir, notes without a
  static Checksums section, missing Nexus heading, empty body, missing
  CHANGELOG section, oversized changelog, bad version; proves no dist
  modification); run in the workflow (after packaging) and locally.
- `.gitattributes` — `* text=auto`; `*.bat text eol=crlf`;
  `config/CrimsonDesertAutoFishing.ini text eol=crlf`.
- `scripts/package-release.ps1` — builds both consumer-only archives (DMM +
  manual) with `.sha256` sidecars and the shared manifest; the workflow runs
  `pwsh -NoProfile -File scripts\package-release.ps1 -Version <v>
  -ExpectedConsumerSha256 <actual built ASI hash>` (fails closed on
  version/hash/entry-set mismatch). No static expected hash is baked into the
  workflow; the published release-body checksums are generated from the exact
  built artifacts by `tools\extract_release_notes.py`.

### Pinned actions (full 40-hex commit SHA — policy §13)

| Action | Version | Commit SHA |
| --- | --- | --- |
| `actions/checkout` | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `actions/setup-python` | v7.1.0 | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |
| `actions/upload-artifact` | v7.0.2 | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |
| `actions/download-artifact` | v8.0.2 | `9000827ccba6bdab643e8b6fd33ac0654aef8333` |
| `softprops/action-gh-release` | v3.1.1 | `4b16ca36ffa01f3b44351ceb81325d21f48602d5` |
| `Nexus-Mods/upload-action` | v1.0.0-beta.11 | `98532f7670c27cbecc78fae03fa3e278147827e2` |

Any change to a pin must update both `.github/workflows/release.yml` and this
table together, through the security gate (policy §13).

### Jobs

- **`build`** (no environment/secrets; `runs-on: windows-2025`;
  `outputs.version`): `actions/checkout` (`fetch-depth: 0`);
  `actions/setup-python` (Python 3.12, x64); `python -m pip install
  pefile==2024.8.26` (pinned dependency — security F4); resolve/validate
  version (tag `^v(\d+\.\d+\.\d+)$` must equal `kModVersion`
  in `src/common.h`; tag commit must be an ancestor of `origin/main`);
  `cmd /c scripts\build-mod.bat`; `python tests\check_source.py`;
  `python tests\verify_artifact.py`; `python tests\verify_artifact.py
  --profile diagnostics`; `python tests\check_consumer_runtime.py --wait 1.5`;
  compute SHA-256 of `dist\CrimsonDesertAutoFishing.asi` and run `pwsh
  -NoProfile -File scripts\package-release.ps1 -Version <v>
  -ExpectedConsumerSha256 <actual>`; `python
  tests\test_extract_release_notes.py` (moved after packaging — it reads
  `dist\release`); run `python tools\extract_release_notes.py --version <v>
  --notes-source docs/releases/<v>.md --changelog-source CHANGELOG.md --asi
  dist\CrimsonDesertAutoFishing.asi --release-dir dist\release --out-dir
  build\ci`; upload artifacts `release-zips`
  (`dist/release/*`) and `release-notes` (`build/ci/*`) with
  `if-no-files-found: error`. No untrusted `${{ … }}` expressions in `run:`
  scripts — tag/version values are passed via `env:` and validated in
  PowerShell. (`tools\check_build_compat.py` needs the local game EXE and
  remains a local pre-tag check.)
- **`publish`** (`needs: build`; `if: github.event_name == 'push' &&
  startsWith(github.ref, 'refs/tags/v')`; `runs-on: windows-2025`;
  `environment: nexus-release`; `permissions: {contents: write}`):
  `actions/download-artifact` for both artifacts (`dist/release/` and
  `build/ci/`); build a multiline `changelog` step output from
  `build/ci/nexus-changelog.txt` via a random-delimiter `$GITHUB_OUTPUT`
  heredoc; create the GitHub Release with `softprops/action-gh-release`
  (`name: Crimson Desert Auto-Fishing <v>`, `tag_name: <tag>`,
  `body_path: build/ci/github-release-notes.md`, 5 assets: DMM ZIP, manual
  ZIP, both `.zip.sha256` sidecars, `<v>.sha256.json`;
  `fail_on_unmatched_files: true`, `draft: false`, `prerelease: false`); then
  two `Nexus-Mods/upload-action` steps using `api_key: ${{
  secrets.NEXUS_API_KEY }}`:
  - **DMM:** `mod_id: 5297`, `file_id: 8741049`, `filename:
    dist/release/CrimsonDesertAutoFishing-<v>-DMM.zip`, `version: <v>`, fixed
    short `description`, `category: main`, `archive_existing_version: true`,
    `primary_mod_manager_download: true`, `allow_mod_manager_download: true`,
    `update_mod_version: true`, `changelog` from the step output.
  - **Manual:** `file_id: 8741064`, `filename:
    dist/release/CrimsonDesertAutoFishing-<v>.zip`, `version: <v>`, fixed
    short `description`, `category: main`, `archive_existing_version: true`,
    `primary_mod_manager_download: false`, `allow_mod_manager_download: false`,
    `update_mod_version: false` (no `mod_id`/`changelog`).

## One-time setup (user, GitHub web UI)

1. Sign in to GitHub as `Irutar` and open
   <https://github.com/Irutar/crimson-desert-auto-fishing>.
2. Confirm Actions are enabled: **Settings → Actions → General**. Allow the
   actions used by the workflow; the workflow requests `contents: write` only
   in the GitHub-release job. If an organization/enterprise policy caps
   `GITHUB_TOKEN`, allow read/write for this repository (default is fine).
   *Optional hardening (recommended):* enable **"Require actions to be pinned
   to a full-length commit SHA"** (GitHub setting `sha_pinning_required`;
   currently off) — the workflow already pins every action by full SHA.
3. **Settings → Environments → New environment** → name `nexus-release` →
   **Configure environment**.
4. **Deployment branches and tags:** choose **Selected branches and tags** →
   add a **tag** rule `v*` (matches only tags starting with `v`). This is the
   §13 tag rule — without it the environment is not restricted.
5. **Required reviewers:** leave off (Option B default: the approved tag push
   is the release decision). Optionally add yourself if you want a manual
   approval click on every publish.
6. **Environment secrets → Add secret:** Name `NEXUS_API_KEY`; Value = your
   Nexus Mods API key (nexusmods.com → account settings → API keys; create a
   dedicated key). Click **Add secret**. The value is encrypted by GitHub and
   cannot be read back; never paste it into chat, issues, files, or workflow
   YAML. Agents never receive or read it.
7. *(Optional, recommended)* **Settings → Rules → Rulesets** (or **Tags**) to
   protect `v*` tags (block deletions/force-pushes).
8. Do not add any other secret to `nexus-release` without amending
   `SECURITY_POLICY.md` §13.

**Verify setup:** Actions tab → workflow "Release" → **Run workflow** on
`main` (`workflow_dispatch`). The dry run must finish build/checks/package
without using any secret and without creating a GitHub Release or Nexus file.

## Pre-tag release checklist (maintainers, before creating the tag)

1. **Version bump:** `kModVersion` in `src\common.h` equals the supported game
   build; the release tag must be `v<major>.<minor>.<patch>` (three numeric
   components matching `kModVersion`) and its commit must be an ancestor of
   `origin/main`. Update diagnostics INI banner, `tests/check_source.py`
   `EXPECTED_MOD_VERSION`, and any version/hash pins in
   `scripts/package-release.ps1`/`tests/verify_artifact.py` for the new build.
2. **Changelog + release notes:** `CHANGELOG.md` must contain a `## <version>`
   section (non-empty, ≤ 65,535 characters — used for the Nexus changelog);
   `docs/releases/<version>.md` holds the release notes and must keep the
   `## Nexus Mods page copy…` heading — everything before that heading becomes
   the GitHub Release body. The repo copy may keep its static/historical
   `## Checksums` block; the workflow strips any `## Checksums` section from
   the notes and appends a generated `## Checksums` table computed from the
   exact uploaded artifacts at tag time (authoritative for the published
   GitHub Release body — no manual doc-hash sync is needed). **Do not hardcode
   artifact hashes/sizes in the `CHANGELOG.md` `## <version>` section for
   future versions:** the Nexus changelog is taken verbatim from that section,
   while the shipped binaries are built by CI at tag time and their checksums
   are generated then (2.07.03's historical section stays as-is; point readers
   to the GitHub Release generated `## Checksums` table instead).
3. **Docs + sign-offs:** `docs/STATUS.md`, `docs/testing/TEST_PLAN.md`,
   `docs/architecture/*` gates, and customer-advocate review/sign-off
   (`docs/product/CUSTOMER_REVIEW.md`) are updated.
4. **Local verification on the exact source:** `scripts\build-mod.bat`
   (0 warnings), `python tests\check_source.py`,
   `python tests\verify_artifact.py --profile consumer`,
   `python tests\verify_artifact.py --profile diagnostics`,
   `python tests\check_consumer_runtime.py`,
   `python tools\check_build_compat.py`, `scripts\package-release.ps1`, then
   `python tests\test_extract_release_notes.py` and `python
   tools\extract_release_notes.py --version <version> --notes-source
   docs\releases\<version>.md --changelog-source CHANGELOG.md --asi
   dist\CrimsonDesertAutoFishing.asi --release-dir dist\release --out-dir
   build\ci` (helper tests/extraction need the packaged `dist\release`); record
   local consumer ASI + archive hashes/sizes for the test report.
5. **Pipeline dry run (recommended, no secrets):** after committing release
   content to `main` through the gate, run the workflow's `workflow_dispatch`
   build-only dry run on `main` to validate build → checks → package → helper
   tests → extraction → artifacts end-to-end. The dry run is **not** a hash
   source for any document: published release-body checksums are generated by
   the tag run from the exact uploaded artifacts (the ASI build is not
   bit-reproducible across runner-image/toolset changes, and
   `-ExpectedConsumerSha256 <actual>` only pins build↔packaging);
   `docs/releases/<version>.md` keeps its static/historical block, which the
   helper strips.
6. **User in-game test** on the exact consumer artifact (diagnostics run first
   when behavior changed), per `docs/testing/TEST_PLAN.md` §M/§N; zero-file/
   no-log checks confirmed.
7. **Commit through the security gate:** `security_gate.py request-git` →
   Security Reviewer `APPROVED` → Orchestrator `verify-git --staged` → commit
   → `verify-git --commit` → push `main`. The tagged commit must be the
   approved release commit on `main`.

## Tag-push release procedure (the release action)

1. **Create annotated tag** on the approved release commit:
   `git tag -a v<version> -m "Crimson Desert Auto-Fishing v<version>"`.
   The tag name must match `v*` (and the workflow's `^v(\d+\.\d+\.\d+)$`
   check + `kModVersion`), and the tagged commit must already be pushed to
   `main` on the remote.
2. **Gate the tag push:** create a `request-git` record for the tag push whose
   purpose names the tag and cites §13 (approved `v*` tag push authorizes the
   workflow's GitHub Release + Nexus file-version upload for this exact
   commit); Security Reviewer `APPROVED`; Orchestrator runs
   `security_gate.py verify-git --repo . --commit <sha>` immediately before
   pushing.
3. **Push the tag:** `git push origin v<version>` (pre-push hook active; never
   `--no-verify`). No further manual GitHub/Nexus action is needed.
4. **Workflow runs automatically:** build both profiles → offline checks →
   package DMM + manual archives → strip static Checksums + generate the
   authoritative `## Checksums` table from the exact artifacts → GitHub
   Release (`v<version>`, generated release notes + 5 assets) → Nexus Mods
   file-version upload via `Nexus-Mods/upload-action` using `nexus-release` /
   `NEXUS_API_KEY` (existing mod `5297` files: DMM `8741049`, manual
   `8741064`, changelog from `CHANGELOG.md`).
5. **Post-release verification:** confirm the Actions run succeeded; verify the
   GitHub Release body's generated `## Checksums` table matches the uploaded
   assets and the `dist/release` `.sha256` sidecars/manifest (the workflow
   generated it from those exact files — this is the authoritative published
   checksum record; the repo's `docs/releases/<version>.md` static block is
   historical and intentionally not published); confirm Nexus mod `5297` lists
   the new version for both files; then update `docs/STATUS.md`/release links
   via an approved commit.
6. **Failure handling:** do not edit or move the tag. Fix on `main`, bump the
   version (or obtain a fresh gate approval for a new commit/tag), and repeat.
   The user's manual Nexus upload of the same verified archives remains the
   fallback. If the key is ever exposed, rotate it in Nexus and update the
   `NEXUS_API_KEY` environment secret.
7. **Partial-publish failure (F8 — GitHub Release exists, Nexus upload failed):**
   the `publish` job creates the GitHub Release first and uploads to Nexus
   afterwards; if a Nexus upload step fails, the GitHub Release exists while
   Nexus still shows the previous file version. Recovery: inspect the Nexus mod
   `5297` file versions first; do **not** blindly re-run the job (it would
   create duplicate Nexus versions); either fix forward with a fresh
   gate-approved commit/tag per policy §6/permissions, or use the manual
   fallback — upload the exact archives from the GitHub Release (identified by
   the workflow-generated checksums) through the user's Nexus account.

## Dry run (no secrets, no publish)

Actions tab → **Release** workflow → **Run workflow** → branch `main` → run.
Verifies build + checks + packaging + helper tests + extraction on current
`main` without touching GitHub Releases or Nexus. It produces no authoritative
checksums for docs (the publish run generates them from its own uploaded
artifacts).

**Validated 2026-12-29 on GitHub:** run `52411511637` (`workflow_dispatch`,
head `f723048`) — `Build and verify` success (15 steps), `Publish release`
skipped as designed, artifacts `release-zips` (5 files) + `release-notes`
verified, generated `## Checksums` table matched the actual artifact hashes;
tags/releases unchanged. The CI-built ASI (192,000 B, `72998B35…`) differs
from the local release artifact `349D8BFC…` as expected (non-reproducible link
timestamp); CI builds are canonical for future tag-driven releases.

## Security summary

Option B exception: `SECURITY_POLICY.md` §13. The key value is never in the
repo, chat, logs, or shared with agents; environment `nexus-release` is
restricted by the `v*` tag rule; actions are SHA-pinned; permissions are least
privilege; workflow/pin changes are release-gated; tag pushes remain
security-gated (gate record binds the exact source + workflow commit).
Residual risk accepted by the user: the Nexus API key is stored as an
encrypted GitHub Environment secret.
