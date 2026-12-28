# Project Status

> Live snapshot of the Crimson Desert Auto-Fishing project. Maintained by the
> version-control agent and updated at every milestone.

## Phase

**v2.07.03 — published (GitHub release `v2.07.03` + Nexus Mods mod 5297); G4 consumer retest PASSED**

The user confirmed the final zero-log consumer build `349D8BFC…0D2E` works in
game ("fishers are caught") and zero-file activity was confirmed (no INI, no
log, no files written) — **G4 PASS**. The in-game smoke test passed on the
pre-bump diagnostics `E9914E39…`, and the **reset-liveness guard** (250 ms
`kCatchLiveWindowMs`; `CATCH_ING` tick tracked on every call; all 10
state-handler detours reset only stale state) fixed the camp / multi-gimmick
reset race found by the first 2.07.03 consumer retest; the fix passed in game on
diagnostics `A8689BBF…925F` (3 catches, RESET ignored, `GET_RESULT` forced 1 at
359 ms). Final artifacts: zero-log consumer `dist\CrimsonDesertAutoFishing.asi`
184,832 B `349D8BFC…0D2E`; diagnostics 218,624 B `A8689BBF…925F` + INI 1,011 B
`A7F17575…14E0`. Automated checks PASS: `check_source` 34 · `verify_artifact`
33/34 · `check_consumer_runtime` 7 · `check_build_compat` 24 (17/17).

DMM = **Definitive Mod Manager** (Nexus mod 633): pure ASI add-on ZIP (`.asi`
at archive root, no manifest/modinfo.json, prefixed opt-in docs).
`scripts\package-release.ps1` pins `349D8BFC…` and builds both release archives
— `CrimsonDesertAutoFishing-2.07.03-DMM.zip` (98,100 B `62B5AADE…5EE2`) and
`CrimsonDesertAutoFishing-2.07.03.zip` (104,055 B `B3CF1E63E32D89774135CFAC87F93CE6D8FED134EE11855FD8308F1C86D3D6AD`).
GitHub release `v2.07.03` carries both archives, and the mod is **published on
Nexus Mods**: <https://www.nexusmods.com/crimsondesert/mods/5297> (game domain
`crimsondesert`, mod ID `5297`, Nexus unique mod ID `38521561683121`, version
`2.07.03`; DMM-compatible MAIN file ID `8741049`, manual MAIN file ID
`8741064`). The publication checklist in
[`releases/2.07.03.md`](releases/2.07.03.md) is kept as a historical record.
Latest release commit/tag `v2.07.03` → `28cd70e7`; current `main`
`f723048c4eb43de3a3e97cd7c8408708d27a961b`. See [`product/CUSTOMER_REVIEW.md`](product/CUSTOMER_REVIEW.md),
[`architecture/CODE_REVIEW.md`](architecture/CODE_REVIEW.md),
[`releases/2.07.03.md`](releases/2.07.03.md), and
[`security/SECURITY_POLICY.md`](security/SECURITY_POLICY.md).

**Release automation — Option B (GitHub Actions), adopted 2026-12-29:** the
tag-triggered workflow `.github/workflows/release.yml` (workflow **Release**,
GitHub id `472254703`) is **committed and pushed** in `2127434`
(tree `84951b5d…`, 2026-12-28T23:45Z): tag `v*` push → build + checks + package
→ GitHub Release → Nexus file-version upload via the protected environment
`nexus-release` secret `NEXUS_API_KEY`; plus a secrets-free `workflow_dispatch`
build-only dry run; the Release body's `## Checksums` table is generated from
the exact uploaded artifacts. Policy:
[`security/SECURITY_POLICY.md`](security/SECURITY_POLICY.md) §13; setup + tag
procedure: [`RELEASE_AUTOMATION.md`](RELEASE_AUTOMATION.md). The tag push
remains security-gated (an approved `v*` tag push authorizes the workflow's
GitHub Release + Nexus upload for that exact commit); a follow-up pins
`pefile==2024.8.26` in the workflow (security F4). **Build-only dry run PASSED
on GitHub** (run `52411511637`, event `workflow_dispatch`, head `f723048`,
~50 s, completed/success): job `Build and verify` passed (15 steps), `Publish
release` skipped as designed; artifacts `release-zips` (5 files) and
`release-notes` verified, the generated `## Checksums` table matched the actual
artifact hashes; runs total=1, tags/releases unchanged. The CI-built ASI
(192,000 B, `72998B35…`) differs from the local release artifact `349D8BFC…`
as expected — CI builds are canonical for future tag-driven releases.
**Remaining:** (a) user one-time GitHub setup — add the `nexus-release`
environment secret `NEXUS_API_KEY` and the `v*` deployment tag rule (optional
hardening `sha_pinning_required`); (b) first tag-driven release (next game-build
release) exercises publish.

## Current artifacts (v2.07.03, 2026-12-28)

| Profile | Artifact | Size (B) | SHA-256 |
| --- | --- | --- | --- |
| Consumer (v2.07.03 release; in-game retest PASSED — zero-file confirmed) | `dist\CrimsonDesertAutoFishing.asi` | 184,832 | `349D8BFC9C45C34EC1DC5858C370AE3193B98B847633B1D7613BAD618A300D2E` |
| Diagnostics (test/support only; in-game PASS) | `dist\diagnostics\CrimsonDesertAutoFishing.asi` | 218,624 | `A8689BBFCF0BC38D7A2A9988ED824F78647773EB142619EF7FC1FCCEA787925F` |
| Diagnostics INI | `dist\diagnostics\CrimsonDesertAutoFishing.ini` | 1,011 | `A7F17575D8A5617D31DCEEDBC8307AFE42C00BD1BB9E551AF4947F16B69314E0` |
| Release archive — DMM (`dist\release\`) | `CrimsonDesertAutoFishing-2.07.03-DMM.zip` (+ `.sha256`, shared `2.07.03.sha256.json`) | 98,100 | `62B5AADE31E894624B7AD21D77DAD770D149929C8761A97050AD21121E695EE2` |
| Release archive — manual (`dist\release\`) | `CrimsonDesertAutoFishing-2.07.03.zip` (+ `.sha256`, shared `2.07.03.sha256.json`) | 104,055 | `B3CF1E63E32D89774135CFAC87F93CE6D8FED134EE11855FD8308F1C86D3D6AD` |
| Nexus artwork (not in the ZIPs) | `dist\nexus\crimson-desert-auto-fishing-banner-1280x720.png`, `…-icon-512.png` (+ editable HTML/SVG sources) | — | generated; see `dist\nexus\README.md` |
| Historical — smoke-tested diagnostics (pre-bump v0.1.0) | `CrimsonDesertAutoFishing.asi` | 216,576 | `E9914E39C1AA3CAD034FCDA9614C15F782007A8A3AA9714683AE02E466E63C7` |
| Historical — pre-liveness-fix 2.07.03 builds (failed in game; do not distribute) | consumer `73B3323D…7894`, `08CEFB3B…68F0`, `778C7DFB…B8D0`; diagnostics `8C6C4B6A…FB91` | — | superseded by the reset-liveness rebuild |

Automated checks (re-run on the final 2.07.03 artifacts by tester, architect, and version-control): `check_source` **PASS (34)** · `verify_artifact` consumer **PASS (33)** · `verify_artifact --profile diagnostics` **PASS (34)** · `check_consumer_runtime` **PASS (7)** · `check_build_compat` **PASS (24, 17/17 prologues)**. Both release archives verified consumer-only: manual 5 flat entries (ASI, README, LICENSE, THIRD_PARTY_NOTICES, CHANGELOG); DMM 3 flat entries (ASI at root, `CrimsonDesertAutoFishing-LICENSE.txt`, `CrimsonDesertAutoFishing-THIRD_PARTY_NOTICES.txt`; no manifest/modinfo.json/INI/log/diagnostics/nexus/scripts). Release gates: see below.

## Agent team

| Agent | Role | Status | Current task | Output |
| --- | --- | --- | --- | --- |
| Orchestrator | Plans, delegates, integrates, reports | Active | v2.07.03 published (GitHub + Nexus mod 5297); post-release closure of issue #8 | Session plan, gate verifications |
| web-research | Public-source research (Nexus 3589, reference repo, build timeline) + DMM spec / Nexus AI-disclosure guidance | Completed | Issue #1 closed; DMM packaging spec + AI-disclosure wording delivered | [`docs/research/RESEARCH_FINDINGS.md`](research/RESEARCH_FINDINGS.md) + DMM spec |
| binary-analysis | Verify RVAs, offsets, state machine on 2.07.03 / 1.0.0.4090 | Completed | Hook table verified for 2.07.03 (issue #2 still open on GitHub) | Analysis notes (`analysis/`, git-ignored) |
| architect | Architecture, acceptance criteria, code review | Completed for this pass | Reset-liveness fix + final artifact record reviewed; gates G3–G8 updated | `docs/architecture/{ARCHITECTURE,ACCEPTANCE_CRITERIA,CODE_REVIEW}.md` |
| implementation | C++ ASI mod source, dual profiles, build script | Completed for this pass | Reset-liveness guard (250 ms) fix; final consumer `349D8BFC…` + diagnostics `A8689BBF…` rebuilt | `src/`, `scripts/build-mod.bat`, `config/` |
| tester | Test plan and automated checks | Completed for this pass | Reset-liveness PASS recorded; final checks 34/33/34/7/24 | `docs/testing/TEST_PLAN.md`, `tests/*` |
| customer-advocate | Product challenger: consumer options, files, disk writes, packaging; veto until fixed or accepted | **FINAL SIGN-OFF — APPROVED FOR PUBLICATION** | Wording + rebuilt manual ZIP `B3CF1E63…D6AD` verified (all §12 must-fixes resolved); conditions: publish exact verified snapshot via security gate; Nexus page is user-manual; later ASI/docs change needs fresh review | [`docs/product/CUSTOMER_REVIEW.md`](product/CUSTOMER_REVIEW.md) (§12 + FINAL SIGN-OFF) |
| security | Security Reviewer: audits snapshots, writes verdicts, owns gate helper + pre-push hook | Active | Release commit + GitHub release/tag/assets approved and post-release verified; next: post-publication docs + issue #8 text requests | Audit report, approval records (session security dir) |
| version-control | Git/GitHub, issues, STATUS.md, CI, releases | Active | Recording Nexus publication (mod 5297) in README/STATUS/release docs; closing issue #8 | `CHANGELOG.md`, `docs/releases/2.07.03.md`, `scripts/package-release.ps1`, README/STATUS/AGENT_WORKFLOW |
| verification | In-game smoke tests (issue #6) + final consumer retest | **PASS** — G4 | Final consumer `349D8BFC…` works in game ("fishers are caught"); zero-file activity confirmed | — |

## Security gate

Policy: [`docs/security/SECURITY_POLICY.md`](security/SECURITY_POLICY.md) (v1.0) — every outbound action (commit + push, tags, force-push, history rewrite, GitHub API writes, Nexus uploads) needs a content-bound `APPROVED` record from the Security Reviewer, verified by the Orchestrator immediately before acting. `scripts/sync-progress.ps1` enforces it fail-closed (`verify-git --staged` before commit, `verify-git --commit HEAD` before push); the `.git/hooks/pre-push` hook re-checks every pushed commit.

**Baseline remediation: completed.** The baseline audit (`req-20261228T200332Z-a71943ff`) was **REJECTED** with blocking findings F1–F4; all were remediated, re-approved, and shipped:

| ID | Finding | Remediation | Status |
| --- | --- | --- | --- |
| F1 | Personal email in commit metadata | Repo-local noreply identity (`37962301+Irutar@users.noreply.github.com`, GitHub email privacy enabled); history rewritten email-only (`6da7037→5c1ebb8`, `bbd80ec→92ed405`, `c7fd78d→edbad34`); lease-pinned force-push under approval `req-20261228T201309Z-95acf5fa` (`c7fd78d→7ba0f21`); local reflogs expired and objects pruned | **Resolved** (branch history + local objects clean; see caveat) |
| F2 | Incomplete `.gitignore` | Secrets, credentials, archives, binaries, IDE and cache patterns added; `config/CrimsonDesertAutoFishing.ini` stays tracked | **Resolved** |
| F3 | Machine-specific `vcvars64.bat` path | `scripts/build-mod.bat` is env/`vswhere`-driven; README build steps generic | **Resolved** |
| F4 | `sync-progress.ps1` did not consult the gate | Fail-closed `verify-git --staged` / `verify-git --commit HEAD` with rollback; workflow docs updated | **Resolved** |

- Approved snapshots shipped: `req-20261228T200949Z-20cfa2ba` (tree `3f6d1cc6…`) → commit `7ba0f21`; `req-20261228T205203Z-7cc91f5d` (tree `62d026da…`) → commit `8731e22` ("feat: split consumer zero-log build from diagnostics test profile", 20 files); `req-20261228T225033Z-a6a5f76e` (tree `48634c70…`, 63 files) → commit `28cd70e7` (release v2.07.03). All passed `verify-git --commit HEAD` and were pushed normally (pre-push hook active). **HEAD on GitHub: `28cd70e7`.**
- **Caveat (H2):** the old personal-email commits `6da7037`, `bbd80ec`, `c7fd78d` are on no branch, but GitHub may still serve them by cached direct SHA (optional GitHub Support purge by the user).
- Every later commit, tag, GitHub issue/comment edit, release text, or Nexus text needs a fresh gate request (`request-git` / `request-text`) → `APPROVED` verdict → orchestrator verify.
- **Published under gate:** release commit `28cd70e7` (`req-20261228T225033Z-a6a5f76e`, snapshot `48634c70…`, 63 files) and GitHub release `v2.07.03` with annotated tag + 5 assets (`req-20261228T225239Z-1aa3fff9`, snapshot `57dd2639…`) — approved, verified, and independently post-release verified by security (`audit\release_v20703_published_verification.md`). Nexus Mods publication (mod 5297) was completed manually by the user and is being recorded in docs + issue #8 under fresh text/git gate requests.

## Release gates (v2.07.03)

Gates per customer-advocate reviews and architect `CODE_REVIEW.md` G3–G8:

| Gate | Owner | Status |
| --- | --- | --- |
| G3 — in-game smoke test (issue #6) on the diagnostics build | user | **PASS** — two passes: (1) 2026-12-28 20:04–20:05 UTC on pre-bump diagnostics `E9914E39…` (2 catches); (2) reset-liveness fix **PASS** on final diagnostics `A8689BBF…925F`: 3 catches in one session, RESET ignored, `GET_RESULT` forced 1 at 359 ms |
| G4 — in-game retest of the final consumer binary `349D8BFC…` | user | **PASS** — user confirmed the final zero-log consumer works in game ("fishers are caught"); zero-file activity confirmed (no INI/log created) |
| G5 — in-game zero-file/no-handle audit on the real EXE | tester/user | **PASS** — host runtime check PASS (7); user in-game retest confirmed zero file activity (no INI/log created) |
| G6 — resource budget | tester/user | **Design-verified, not profiled** — no persistent mod thread (worker exits after init), no steady handles, no disk I/O, no background polling; the 326 MB version-guard read/hash runs once in the worker thread before hooks; no formal FPS/memory profiling recorded |
| G7 — sign-offs + sync | customer-advocate / security / version-control | **Final** — customer-advocate FINAL SIGN-OFF recorded (release wording + manual ZIP `B3CF1E63…D6AD` verified); security gate approved release commit `28cd70e7` (`req-20261228T225033Z-a6a5f76e`) and GitHub release `v2.07.03` (`req-20261228T225239Z-1aa3fff9`); docs aligned |
| G8 — packaging | version-control | **Final** — DMM `CrimsonDesertAutoFishing-2.07.03-DMM.zip` 98,100 B `62B5AADE…5EE2` (Nexus file ID `8741049`); manual `CrimsonDesertAutoFishing-2.07.03.zip` 104,055 B `B3CF1E63E32D89774135CFAC87F93CE6D8FED134EE11855FD8308F1C86D3D6AD` (Nexus file ID `8741064`); `.sha256` + `2.07.03.sha256.json`; published on GitHub release `v2.07.03` and Nexus Mods mod 5297 |

## GitHub milestones

| Milestone | GitHub milestone | Issues | Status |
| --- | --- | --- | --- |
| v0.1.0 — Research & binary verification | [#1](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/1) | #1 (closed), #2 (open) | In progress — 1/2 |
| v0.2.0 — Core mod implementation | [#2](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/2) | #3, #4 | Shipped in v2.07.03 (`28cd70e7`) — core ASI + dual-profile + reset-liveness fix; #3/#4 closure pending |
| v0.3.0 — Full auto-fishing & configuration | [#3](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/3) | #5 | Pending — auto-cast/auto-hook deferred, not advertised |
| v0.4.0 — Validation & release packaging | [#4](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/4) | #6, #7 | G3/G4 PASS; GitHub release `v2.07.03` + Nexus files published; #6/#7 closure pending |
| v1.0.0 — Nexus Mods release | [#5](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/5) | #8 | **Published** — <https://www.nexusmods.com/crimsondesert/mods/5297> (mod 5297; DMM file `8741049`, manual file `8741064`); #8 closed (GitHub milestone closeout pending) |

## Open issues

| # | Title | Labels | Milestone | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| [#2](https://github.com/Irutar/crimson-desert-auto-fishing/issues/2) | Verify fishing RVAs, offsets, and state machine in CrimsonDesert.exe 1.0.0.4090 | `binary-analysis` | v0.1.0 | binary-analysis | Open — hook table delivered; closure pending |
| [#3](https://github.com/Irutar/crimson-desert-auto-fishing/issues/3) | Implement core AutoFishing ASI: skip reel minigame after hook | `implementation` | v0.2.0 | implementation | Open — shipped in v2.07.03 (`28cd70e7`: core ASI + reset-liveness fix); closure pending |
| [#4](https://github.com/Irutar/crimson-desert-auto-fishing/issues/4) | Add version guard, INI config, and logging | `implementation` | v0.2.0 | implementation | Open — version guard + zero-config/zero-log consumer profile done (diagnostics keeps INI/log); pending closure |
| [#5](https://github.com/Irutar/crimson-desert-auto-fishing/issues/5) | Add optional full auto-cast/auto-hook mode | `implementation` | v0.3.0 | implementation | Open — not implemented, deferred and not advertised |
| [#6](https://github.com/Irutar/crimson-desert-auto-fishing/issues/6) | In-game smoke test & validation checklist for build 1.0.0.4090 | `verification` | v0.4.0 | verification / user | Open — smoke test + reset-liveness PASS + final consumer retest PASS (G4); closure via approved text |
| [#7](https://github.com/Irutar/crimson-desert-auto-fishing/issues/7) | Add CI build workflow and release packaging | `version-control` | v0.4.0 | version-control | Open — dual-archive packager built and run; GitHub release `v2.07.03` published; Option B GitHub Actions release workflow `.github/workflows/release.yml` committed/pushed (`2127434`; workflow `Release` active, id `472254703`); `workflow_dispatch` build-only dry run PASSED (run `52411511637`, head `f723048`, artifacts + generated Checksums verified); closure pending the first tag-driven release |
| [#8](https://github.com/Irutar/crimson-desert-auto-fishing/issues/8) | Nexus Mods publication (manual via user account/API key) | `release` | v1.0.0 | release (orchestrator + user) | **Closed** — published: <https://www.nexusmods.com/crimsondesert/mods/5297> (mod ID `5297`, Nexus unique mod ID `38521561683121`; DMM file `8741049`, manual file `8741064`; version 2.07.03) |

Issues #2–#7 are open on GitHub; #8 is closed (published on Nexus Mods). Issue/comment updates require an approved `request-text`.

## Research highlights

Web research is complete (issue #1). Full details: [`research/RESEARCH_FINDINGS.md`](research/RESEARCH_FINDINGS.md).

- **Nexus #3589 "Auto Fishing"** (Koonie / sughoon1, uploaded 25 Sep 2026) is pinned to
  game build 2.03.02 / EXE 1.0.0.2976; it checks the executable profile and logs
  `REFUSED: executable profile mismatch` on newer builds (2.04.02 on Oct 31, 2.07.x on Dec 19).
- **Nexus HTTP 403** is a Cloudflare managed challenge (`Cf-Mitigated: challenge`), not a
  CrowdStrike block.
- **Current game build: 2.07.03 / EXE 1.0.0.4090** (17 Dec 2026); no patches since. Fishing
  RVAs shift almost every patch, but 2.07.02 and 2.07.03 share the same fishing addresses.
- **`necroin/crimson-desert-auto-fish`** (single commit `6c7730c`, 26 Dec 2026) is statically
  clean (no network/registry/cross-process code) but hooks the **wrong RVA**:
  `0x14C1C50` is `CheckFishableGimmickFromCatch`; `CheckSuccessCatchByFishing` is
  `0x14C1C00`. Our mod corrects this and adds a version guard.
- **Fishbane** (Nexus #4596, v1.3, 12 Dec 2026) offers full automation on 2.07.x — proof
  that auto-cast/auto-hook is feasible. Never run overlapping fishing ASIs together.

## Completed milestones / log

- **2026-12-29 — Release automation decision: Option B (GitHub Actions) (user / orchestrator / implementation / architect / security):**
  - User chose **Option B**: tag-triggered GitHub Actions workflow `.github/workflows/release.yml` (push of tag `v*` → build both profiles + checks + package → GitHub Release → Nexus Mods file-version upload for mod `5297` via `Nexus-Mods/upload-action`, environment `nexus-release` secret `NEXUS_API_KEY`), plus a secrets-free `workflow_dispatch` build-only dry run.
  - Security policy amended to **v1.1**: new `SECURITY_POLICY.md` §13 "Approved GitHub Actions release workflow" (explicit user-approved exception; SHA-pinned actions, least-privilege permissions, `v*` environment tag rule, tag push remains gate-approved and authorizes the workflow's publish for that exact commit; key value never in repo/chat/logs/agents), with §2/§3/§5/§9/§12 aligned.
  - Docs added/updated: `docs/RELEASE_AUTOMATION.md` (overview, pinned action SHAs, jobs, user one-time GitHub setup, pre-tag checklist, tag-push procedure, dry run), `docs/AGENT_WORKFLOW.md` release flow, `docs/releases/2.07.03.md` operational note.
  - Committed & pushed (**`2127434`**, tree `84951b5d…`, 2026-12-28T23:45Z): `.github/workflows/release.yml` (workflow `Release`, GitHub id `472254703`; jobs `build`/`publish`; `windows-2025`; all actions SHA-pinned), `tools/extract_release_notes.py` (strips static `## Checksums` and appends the workflow-generated authoritative checksum table from the exact artifacts), `tests/test_extract_release_notes.py` (35 assertions), `.gitattributes` (`* text=auto`, `*.bat text eol=crlf`, INI `eol=crlf`), and these docs; security follow-up pins `pefile==2024.8.26` in the workflow (F4).
  - **Build-only dry run PASSED on GitHub** (2026-12-29, run `52411511637`, event `workflow_dispatch`, head `f723048`, ~50 s, completed/success): job `Build and verify` success (15 steps), `Publish release` skipped as designed; artifacts `release-zips` (5 files) + `release-notes` verified, the generated `## Checksums` table matched the actual artifact hashes; runs total=1, tags/releases unchanged. CI-built ASI 192,000 B `72998B35…` differs from the local release artifact `349D8BFC…` as expected — CI build is canonical for future tag-driven releases.
  - **Remaining:** (a) user one-time GitHub setup — Environment `nexus-release` secret `NEXUS_API_KEY` + deployment tag rule `v*` (exact steps in `docs/RELEASE_AUTOMATION.md`; optional `sha_pinning_required`); (b) first tag-driven release (next game-build release) exercises publish; F8 note (GitHub Release created before Nexus upload — recover by inspecting Nexus versions, never blind re-run) documented in `docs/RELEASE_AUTOMATION.md`.
- **2026-12-28 (22:53 UTC GitHub / 23:20 UTC Nexus; 2026-12-29 local) — v2.07.03 published on GitHub + Nexus Mods: mod 5297 (user / version-control / security):**
  - GitHub: release commit `28cd70e7` (tree `48634c70…`, 63 files; `req-20261228T225033Z-a6a5f76e`) pushed; annotated tag `v2.07.03` → `28cd70e7` pushed with pre-push hook active; GitHub release <https://github.com/Irutar/crimson-desert-auto-fishing/releases/tag/v2.07.03> (id 501582180, name "Crimson Desert Auto-Fishing v2.07.03", body = approved release notes) with 5 assets — DMM ZIP 98,100 B `62B5AADE…5EE2`, manual ZIP 104,055 B `B3CF1E63…D6AD`, both `.sha256` sidecars, `2.07.03.sha256.json` (`req-20261228T225239Z-1aa3fff9`); security independently verified the published release.
  - Nexus Mods: user published the mod page and files manually (page copy, AI disclosure, uploads): <https://www.nexusmods.com/crimsondesert/mods/5297> — game domain `crimsondesert`, numeric mod ID `5297`, Nexus unique mod ID `38521561683121`, version 2.07.03; DMM-compatible MAIN file ID `8741049` (`CrimsonDesertAutoFishing-2.07.03-DMM.zip`), manual (non-DMM) file ID `8741064` (`CrimsonDesertAutoFishing-2.07.03.zip`).
  - README (Nexus download link for our page, distinct from inspiration mod 3589), STATUS, and `docs/releases/2.07.03.md` updated to the published state; Nexus publication checklist marked fulfilled (kept as a historical record); operational note records mod/file IDs for future updates. Issue #8 closed with publication summary (approved `request-text`); Nexus update-automation choice pending the user's decision.
- **2026-12-28 — User confirmed final consumer build; G4 PASS; release v2.07.03 prepared (user / version-control / customer-advocate):**
  - User in-game retest **PASS** on the final zero-log consumer `349D8BFC…0D2E`: catches work ("fishers are caught"); zero-file activity confirmed (no INI/log created) — **G4 PASS**.
  - Release wording flipped to release-ready across README, STATUS, and release notes (GitHub release `v2.07.03`; Nexus upload pending the user).
  - Customer-advocate §12 must-fix 2 applied: AI disclosure reworded consistently (majority of C++ source/tests/build scripts/docs AI-generated; AI Media artwork; human direction/verification stated separately; checklist step 3 now AI-Generated Content + AI Media) plus nice-to-haves (camp-scoped reset claim, GitHub URLs, concrete permission suggestion).
  - Archives rebuilt via `scripts\package-release.ps1` (pinned `349D8BFC…`): manual `CrimsonDesertAutoFishing-2.07.03.zip` 104,055 B `B3CF1E63E32D89774135CFAC87F93CE6D8FED134EE11855FD8308F1C86D3D6AD`; DMM `CrimsonDesertAutoFishing-2.07.03-DMM.zip` 98,100 B `62B5AADE…5EE2` (unchanged); `.sha256` + manifest refreshed; checksum references updated.
  - Customer-advocate **FINAL SIGN-OFF — APPROVED FOR PUBLICATION** recorded (release wording + rebuilt manual ZIP `B3CF1E63…D6AD` verified; all §12 must-fixes resolved); release snapshot staged for the security gate (`request-git`).
- **2026-12-28 — Reset-liveness fix PASSED in game; final consumer candidate; DMM + Nexus packaging (user / implementation / tester / architect / web-research / version-control):**
  - First 2.07.03 consumer retest exposed a camp / multi-gimmick reset race in which a state-handler reset could cancel the forced catch. Implementation added the **reset-liveness guard** (250 ms `kCatchLiveWindowMs`; `CATCH_ING` tick tracked on every call via `NoteCatchIngTick`; all 10 state-handler detours reset only stale state) and rebuilt both profiles.
  - User in-game **PASS** on final diagnostics `A8689BBF…925F` (218,624 B) + INI `A7F17575…14E0`: three catches in one session, RESET ignored → `GET_RESULT` forced 1 at 359 ms.
  - Final zero-log consumer `dist\CrimsonDesertAutoFishing.asi` 184,832 B `349D8BFC…0D2E` installed in `bin64` for the user's quick final retest. Checks: `check_source` 34, `verify_artifact` 33/34, `check_consumer_runtime` 7, `check_build_compat` 24 (17/17).
  - web-research delivered the DMM (Definitive Mod Manager, Nexus mod 633) packaging spec and Nexus AI-disclosure guidance. `scripts\package-release.ps1` now pins `349D8BFC…` and builds both archives: `CrimsonDesertAutoFishing-2.07.03-DMM.zip` 98,100 B `62B5AADE…5EE2` (3 flat entries — ASI at root + prefixed license/notices, no manifest) and `CrimsonDesertAutoFishing-2.07.03.zip` 104,055 B `B3CF1E63…D6AD` (5 flat entries); `.sha256` sidecars + `2.07.03.sha256.json` manifest.
  - README/STATUS/CHANGELOG/release notes rewritten (final candidate; DMM install option; AI disclosure; Nexus publication checklist for the user; repo-URL doc links in packaged README). Uncommitted — awaiting customer-advocate review and gate approval.
- **2026-12-28 — Customer-advocate §11 pre-release review (customer-advocate)** *(artifacts then were pre-liveness-fix — superseded)* **:**
  - Verdict: **APPROVED for consumer retest / CONDITIONAL release approval**; Nexus artwork (banner 1280×720, icon 512) **APPROVED — no must-fix**; README, CHANGELOG, `docs/releases/2.07.03.md`, and package layout/hashes (consumer `73B3323D…`, ZIP `59778A17…`) verified accurate.
  - **Must-fix before publication:** the current ZIP embeds a pre-release README — after G4 consumer retest + resource budget (G6) are recorded, flip README, release notes, and STATUS to release-ready wording, rebuild the ZIP via `scripts\package-release.ps1`, record the new size/SHA-256/manifest, and obtain final package sign-off. **The current `59778…` ZIP must not be published as final.**
  - Nice-to-have (non-blocking): point packaged README doc links at repository URLs (or omit repo-only links); optional artwork wording "caught ~350 ms after hook"; optional stale GitHub issue #3 text (9→15 hooks) via approved `request-text`.
- **2026-12-28 — Smoke test PASS, version policy 2.07.03, release preparation (user / implementation / tester / architect / version-control)** *(historical — pre-liveness-fix `73B3…` / `8C6C…` artifacts superseded by the reset-liveness rebuild above)* **:**
  - User in-game smoke test **PASS** (20:04–20:05 UTC) on the pre-bump diagnostics build `E9914E39…` (v0.1.0): cast + bait → right-button hook → reel/struggle minigame skipped, instant catch; two consecutive catches logged and archived (QA log in session files).
  - User directives: mod version mirrors the game build → release version **2.07.03**; future releases follow game builds; release automation desired.
  - Implementation bumped `kModVersion` to `2.07.03` and rebuilt: consumer `dist\CrimsonDesertAutoFishing.asi` 184,320 B `73B3323D…7894`; diagnostics `dist\diagnostics\CrimsonDesertAutoFishing.asi` 217,088 B `8C6C4B6A…FB91` + INI 1,011 B `A7F17575…14E0`. Checks PASS: `check_source` 31, `verify_artifact` 33/34, `check_consumer_runtime` 7, `check_build_compat` 24.
  - Orchestrator installed the clean consumer 2.07.03 ASI in `bin64` (hash verified; old test INI/log removed); user quick consumer retest pending.
  - Nexus artwork generated in `dist\nexus\` (banner 1280×720 PNG, icon 512 PNG, editable HTML/SVG; never packaged in the mod ZIP).
  - Release-prep docs created: `CHANGELOG.md`, `docs/releases/2.07.03.md`, `scripts/package-release.ps1`; consumer-only ZIP built and verified: `dist\release\CrimsonDesertAutoFishing-2.07.03.zip` 102,384 B `59778A17…A5A8` (5 entries: ASI + README/LICENSE/THIRD_PARTY_NOTICES/CHANGELOG; `.sha256` + manifest written). Uncommitted — awaiting customer-advocate review and gate approval.
- **2026-12-28 — Dual-profile consumer/diagnostics build, verification, and customer-advocate post-implementation review (implementation / tester / architect / customer-advocate)** *(pre-version-bump artifacts; superseded by the 2.07.03 rebuild above)* **:**
  - Dual-profile build complete: consumer `dist\CrimsonDesertAutoFishing.asi` (184,320 B, `B94ACE93…E101`; zero-config, zero-log, single file, static `/MT` CRT with pinned CRT-inherent imports) and diagnostics `dist\diagnostics\CrimsonDesertAutoFishing.asi` (217,088 B, `EC317185…1119`) + INI (1,009 B, `221D8677…330B`).
  - Automated checks all PASS: `check_source` 30, `verify_artifact` consumer 33 / diagnostics 34, `check_consumer_runtime` 7, `check_build_compat` 24 (17/17 prologues).
  - customer-advocate post-implementation verdict (§10): **APPROVED for user smoke test / consumer retest only — NOT for release**; conditions: pending user tests, in-game resource budget, final sign-off.
  - Installed `bin64` remains the pre-split test build (`E9914E39…`, 216,576 B), untouched for the pending smoke test.
  - Docs updated (architecture, test plan, customer review, README, AGENT_WORKFLOW, this file); the dual-profile snapshot is being submitted for a `request-git` gate review — no commit/push until approved.
- **2026-12-28 — Security remediation committed & force-pushed; test build installed; customer-advocate review (version-control / implementation / customer-advocate):**
  - F1–F4 fixed, approved (`req-20261228T200949Z-20cfa2ba`, snapshot `3f6d1cc6…`; rewrite `req-20261228T201309Z-95acf5fa`) and pushed: commit `7ba0f21` (30 files changed), `verify-git --commit HEAD` PASS, `verify-rewrite` PASS, lease-pinned force-push `c7fd78d → 7ba0f21`.
  - All four commits on `main` use `37962301+Irutar@users.noreply.github.com`; local reflogs expired and objects pruned (local deep scan: no old email). Old `6da7037`, `bbd80ec`, `c7fd78d` are on no branch, but GitHub may still serve them by cached direct SHA (optional GitHub Support purge).
  - Test build (logging enabled) installed in the game's `bin64`; in-game smoke test (issue #6) pending the user.
  - customer-advocate first review in [`docs/product/CUSTOMER_REVIEW.md`](product/CUSTOMER_REVIEW.md): consumer release **not approved** pending fixes; consumer decisions: zero-config/zero-log single ASI, automatic activation, logging compiled out, no consumer INI, internal constants 350 ms / 15,000 ms, no hotkey/indicator.
- **2026-12-28 — Security gate baseline + remediation (version-control + security):**
  - Baseline security audit (`req-20261228T200332Z-a71943ff`) returned **REJECTED** with blocking findings F1–F4 (commit email PII, `.gitignore`, machine-specific build path, ungated sync script); policy v1.0 adopted in `docs/security/SECURITY_POLICY.md`.
  - F1 fixed: repo-local noreply identity set (global config untouched); commits rewritten `6da7037→5c1ebb8`, `bbd80ec→92ed405`, `c7fd78d→edbad34` (author/committer email only; trees, messages, names, dates identical); local reflogs/objects pruned after the approved push.
  - F2/F4 fixed: hardened `.gitignore`; `scripts/sync-progress.ps1` verifies the staged tree and the commit via `security_gate.py` before pushing; `docs/AGENT_WORKFLOW.md` documents the gate for all Git/GitHub/Nexus actions.
- **2026-12-28 — Web research complete (issue #1 closed, web-research):**
  - Documented Nexus #3589 "Auto Fishing", the necroin reference repo, the CDAL build timeline (2.03.02 → 2.07.03), competing fishing mods, and the ASI modding stack in [`docs/research/RESEARCH_FINDINGS.md`](research/RESEARCH_FINDINGS.md).
  - Key result: the reference implementation hooks the wrong function (`0x14C1C50` vs `0x14C1C00`); current build is 2.07.03 / EXE 1.0.0.4090, and the original Nexus mod refuses newer builds.
- **2026-12-28 — Repository bootstrap (v0.1.0 groundwork, version-control):**
  - Created public GitHub repo `Irutar/crimson-desert-auto-fishing` (default branch `main`) with topics `crimson-desert`, `crimson-desert-mods`, `autofishing`, `asi-loader`, `minhook`.
  - Created labels (`research`, `binary-analysis`, `implementation`, `verification`, `release`, `version-control`) and 5 milestones (v0.1.0–v1.0.0).
  - Created issues #1–#8 with owners, checklists, labels, and milestones.
  - Initialized git on `main`, vendored MinHook in `third_party/minhook` (nested `.git` removed), added MIT `LICENSE`, `THIRD_PARTY_NOTICES.md`, `README.md`, docs, issue templates, `.gitignore`, and `scripts/sync-progress.ps1`.
  - Initial commit pushed to `origin/main`.

## Next steps

1. version-control: close #8 (via approved `request-text`); remaining post-release GitHub issue updates for #2–#7 via approved `request-text`; Option B workflow `2127434` is pushed and the `workflow_dispatch` dry run PASSED (run `52411511637`, head `f723048`) — keep #7 open until the first tag-driven release succeeds.
2. user: complete the one-time Option B GitHub setup — **Settings → Environments → `nexus-release`**: add secret `NEXUS_API_KEY` and deployment tag rule `v*` (exact steps in `docs/RELEASE_AUTOMATION.md`); optional hardening: **Settings → Actions → General → "Require actions to be pinned to a full-length commit SHA"** (currently off). Future game-build releases then go through the tag-triggered `.github/workflows/release.yml` (approved `v*` tag push → automatic GitHub Release + Nexus file-version update for mod `5297`, files `8741049` DMM / `8741064` manual).
3. future: optional DMM PE `VS_VERSION_INFO` polish (new artifact → new tests/release) and optional artwork copy tweak.

---

*Last updated: 2026-12-28 23:52 UTC (version-control agent)*
