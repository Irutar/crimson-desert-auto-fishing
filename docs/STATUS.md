# Project Status

> Live snapshot of the Crimson Desert Auto-Fishing project. Maintained by the
> version-control agent and updated at every milestone.

## Phase

**v0.1.0 release candidate — consumer build prepared and verified; awaiting user smoke test + consumer retest; NOT release-ready**

The dual-profile build is complete: the consumer artifact is zero-config,
zero-log, single file (logging compiled out, internal constants 350 ms /
15,000 ms), and the diagnostics build keeps INI + logging for testing/support.
All automated checks pass, the architect's final review records no new blockers,
and the customer-advocate post-implementation review **approves the builds for
the user smoke test and consumer retest only — NOT for release**. The old
pre-split test build (`E9914E39…`, 216,576 B) remains installed in `bin64`
untouched for the pending user smoke test (issue #6). The dual-profile changes
are staged for a `request-git` gate review; HEAD on GitHub is still `7ba0f21`.
See [`product/CUSTOMER_REVIEW.md`](product/CUSTOMER_REVIEW.md),
[`architecture/CODE_REVIEW.md`](architecture/CODE_REVIEW.md), and
[`security/SECURITY_POLICY.md`](security/SECURITY_POLICY.md).

## Current artifacts (2026-12-28)

| Profile | Artifact | Size (B) | SHA-256 |
| --- | --- | --- | --- |
| Consumer (release build) | `dist\CrimsonDesertAutoFishing.asi` | 184,320 | `B94ACE93146EF642746BA8312DCBCAEC9D6289B847B1DE70D0F85F52103BE101` |
| Diagnostics (test/support) | `dist\diagnostics\CrimsonDesertAutoFishing.asi` | 217,088 | `EC317185FE379ACBDA6A6AEAAAD74CB80860197680337D256C4F42BFC39E1119` |
| Diagnostics INI | `dist\diagnostics\CrimsonDesertAutoFishing.ini` | 1,009 | `221D867724A5506B06BE2FB132DB723D4408A0B1781FA03E93FE4601C1633B0B` |
| Installed `bin64` test build (pre-split, untouched) | `CrimsonDesertAutoFishing.asi` (+ 726-byte INI) | 216,576 | `E9914E39C1AA3CAD034FCDA9614C15F782007A8A3AA9714683AE02E466E63C7` |

Automated checks (re-run 2026-12-28 by version-control): `check_source` **PASS (30)** · `verify_artifact` consumer **PASS (33)** · `verify_artifact --profile diagnostics` **PASS (34)** · `check_consumer_runtime` **PASS (7)** · `check_build_compat` **PASS (24, 17/17 prologues)**. Not release-ready — see Release gates below.

## Agent team

| Agent | Role | Status | Current task | Output |
| --- | --- | --- | --- | --- |
| Orchestrator | Plans, delegates, integrates, reports | Active | Coordinating user smoke test, consumer retest, gate approval, release gates | Session plan, gate verifications |
| web-research | Public-source research (Nexus 3589, reference repo, build timeline) | Completed | Issue #1 closed | [`docs/research/RESEARCH_FINDINGS.md`](research/RESEARCH_FINDINGS.md) |
| binary-analysis | Verify RVAs, offsets, state machine on 2.07.03 / 1.0.0.4090 | Completed | Hook table verified for 2.07.03 (issue #2 still open on GitHub) | Analysis notes (`analysis/`, git-ignored) |
| architect | Architecture, acceptance criteria, code review | Completed for this pass | Final consumer-build review; gates G3–G8 recorded, no new blockers | `docs/architecture/{ARCHITECTURE,ACCEPTANCE_CRITERIA,CODE_REVIEW}.md` |
| implementation | C++ ASI mod source, dual profiles, build script | Completed for this pass | Dual-profile build: consumer (zero-config/zero-log) + diagnostics (INI, logs) | `src/`, `scripts/build-mod.bat`, `config/` |
| tester | Test plan and automated checks | Completed for this pass | Dual-profile tests, runtime no-file check, TEST_PLAN record filled | `tests/{check_source,verify_artifact,check_consumer_runtime}.py`, `docs/testing/TEST_PLAN.md` |
| customer-advocate | Product challenger: consumer options, files, disk writes, packaging; veto until fixed or accepted | Post-implementation review delivered | **Approved for smoke test/retest only — NOT for release**; conditions: user tests, resource budget, final sign-off | [`docs/product/CUSTOMER_REVIEW.md`](product/CUSTOMER_REVIEW.md) §10 |
| security | Security Reviewer: audits snapshots, writes verdicts, owns gate helper + pre-push hook | Active | Reviewing the dual-profile snapshot (`request-git`) next | Audit report, approval records (session security dir) |
| version-control | Git/GitHub, issues, STATUS.md, CI, releases | Active | Docs sync + `request-git` for the dual-profile snapshot (no commit/push yet) | STATUS/README/AGENT_WORKFLOW, gate request |
| verification | In-game smoke tests (issue #6) + consumer retest (N1–N10) | Waiting | Pending user smoke test on installed test build; consumer retest after | — |

## Security gate

Policy: [`docs/security/SECURITY_POLICY.md`](security/SECURITY_POLICY.md) (v1.0) — every outbound action (commit + push, tags, force-push, history rewrite, GitHub API writes, Nexus uploads) needs a content-bound `APPROVED` record from the Security Reviewer, verified by the Orchestrator immediately before acting. `scripts/sync-progress.ps1` enforces it fail-closed (`verify-git --staged` before commit, `verify-git --commit HEAD` before push); the `.git/hooks/pre-push` hook re-checks every pushed commit.

**Baseline remediation: completed.** The baseline audit (`req-20261228T200332Z-a71943ff`) was **REJECTED** with blocking findings F1–F4; all were remediated, re-approved, and shipped:

| ID | Finding | Remediation | Status |
| --- | --- | --- | --- |
| F1 | Personal email in commit metadata | Repo-local noreply identity (`37962301+Irutar@users.noreply.github.com`, GitHub email privacy enabled); history rewritten email-only (`6da7037→5c1ebb8`, `bbd80ec→92ed405`, `c7fd78d→edbad34`); lease-pinned force-push under approval `req-20261228T201309Z-95acf5fa` (`c7fd78d→7ba0f21`); local reflogs expired and objects pruned | **Resolved** (branch history + local objects clean; see caveat) |
| F2 | Incomplete `.gitignore` | Secrets, credentials, archives, binaries, IDE and cache patterns added; `config/CrimsonDesertAutoFishing.ini` stays tracked | **Resolved** |
| F3 | Machine-specific `vcvars64.bat` path | `scripts/build-mod.bat` is env/`vswhere`-driven; README build steps generic | **Resolved** |
| F4 | `sync-progress.ps1` did not consult the gate | Fail-closed `verify-git --staged` / `verify-git --commit HEAD` with rollback; workflow docs updated | **Resolved** |

- Approved snapshot: request `req-20261228T200949Z-20cfa2ba`, tree `3f6d1cc6ab09f6f955061b2de50e954cd41f74a9` → commit `7ba0f216cf34b68cb9c7c2431d3f1a5c3b7e50e1` (HEAD, pushed to `origin/main`).
- **Caveat (H2):** the old personal-email commits `6da7037`, `bbd80ec`, `c7fd78d` are on no branch, but GitHub may still serve them by cached direct SHA (optional GitHub Support purge by the user).
- Every later commit, tag, GitHub issue/comment edit, or Nexus text needs a fresh gate request (`request-git` / `request-text`) → `APPROVED` verdict → orchestrator verify.
- A `request-git` for the dual-profile snapshot (consumer/diagnostics split, tests, docs) is being submitted; nothing new is committed or pushed until it is approved.

## Release gates (remaining)

Consumer release is **not ready**: open gates per customer-advocate §10 and architect `CODE_REVIEW.md` G3–G8:

| Gate | Owner | Status |
| --- | --- | --- |
| G3 — in-game smoke test (issue #6) on the installed pre-split test build (`E9914E39…`) or the audited diagnostics build | user | **Pending** — do not replace the installed build before the test |
| G4 — in-game retest of the final consumer binary `B94ACE93…` (N1–N10: launch, first catch, 5+ catches, cancel/recast, restart, wrong-build fail-closed, zero-file checks, uninstall) | user | **Pending** |
| G5 — in-game zero-file/no-handle audit on the real EXE (first + second launch; Process Monitor or before/after listing) | tester/user | **Partial** — host runtime check PASS (7); in-game audit pending |
| G6 — resource budget: 326 MB version-guard startup cost, memory delta, no persistent thread/steady handles, no measurable FPS impact | tester/user | **Pending** |
| G7 — sign-offs + sync: customer-advocate final sign-off, security gate approval for Git writes, docs aligned | customer-advocate / security / version-control | **In progress** — docs synced; final sign-off pending tests |
| G8 — packaging: consumer archive contains only `CrimsonDesertAutoFishing.asi` (+ LICENSE/README as chosen); never `dist\diagnostics\`, INI, or logs | version-control | **Recorded** — consumer artifact hash/size recorded; package at release time |

## GitHub milestones

| Milestone | GitHub milestone | Issues | Status |
| --- | --- | --- | --- |
| v0.1.0 — Research & binary verification | [#1](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/1) | #1 (closed), #2 (open) | In progress — 1/2 |
| v0.2.0 — Core mod implementation | [#2](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/2) | #3, #4 | In progress — core ASI committed (`7ba0f21`); dual-profile build ready for gate request |
| v0.3.0 — Full auto-fishing & configuration | [#3](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/3) | #5 | Pending — auto-cast/auto-hook deferred, not advertised |
| v0.4.0 — Validation & release packaging | [#4](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/4) | #6, #7 | Pending — smoke test + consumer retest awaiting user |
| v1.0.0 — Nexus Mods release | [#5](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/5) | #8 | Pending |

## Open issues

| # | Title | Labels | Milestone | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| [#2](https://github.com/Irutar/crimson-desert-auto-fishing/issues/2) | Verify fishing RVAs, offsets, and state machine in CrimsonDesert.exe 1.0.0.4090 | `binary-analysis` | v0.1.0 | binary-analysis | Open — hook table delivered; closure pending |
| [#3](https://github.com/Irutar/crimson-desert-auto-fishing/issues/3) | Implement core AutoFishing ASI: skip reel minigame after hook | `implementation` | v0.2.0 | implementation | Open — core ASI committed (`7ba0f21`); dual-profile build ready, pending gate + commit |
| [#4](https://github.com/Irutar/crimson-desert-auto-fishing/issues/4) | Add version guard, INI config, and logging | `implementation` | v0.2.0 | implementation | Open — version guard done; profiles split (consumer zero-config/zero-log, diagnostics keeps INI/log) |
| [#5](https://github.com/Irutar/crimson-desert-auto-fishing/issues/5) | Add optional full auto-cast/auto-hook mode | `implementation` | v0.3.0 | implementation | Open — not implemented, deferred and not advertised |
| [#6](https://github.com/Irutar/crimson-desert-auto-fishing/issues/6) | In-game smoke test & validation checklist for build 1.0.0.4090 | `verification` | v0.4.0 | verification / user | Open — installed pre-split test build awaits user smoke test; consumer retest N1–N10 after |
| [#7](https://github.com/Irutar/crimson-desert-auto-fishing/issues/7) | Add CI build workflow and release packaging | `version-control` | v0.4.0 | version-control | Open — pending |
| [#8](https://github.com/Irutar/crimson-desert-auto-fishing/issues/8) | Nexus Mods publication (manual via user account/API key) | `release` | v1.0.0 | release (orchestrator + user) | Open — pending |

All of #2–#8 are open on GitHub as of 2026-12-28; issue/comment updates require an approved `request-text`.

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

- **2026-12-28 — Dual-profile consumer/diagnostics build, verification, and customer-advocate post-implementation review (implementation / tester / architect / customer-advocate):**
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

1. user: run the pending in-game smoke test (issue #6) on the installed pre-split test build (`E9914E39…`) or the audited diagnostics build — do not replace the installed build before the test; report the results.
2. user + customer-advocate: install only the consumer ASI (`B94ACE93…`) into a clean `bin64` and run the consumer retest N1–N10 (launch, first catch, 5+ catches, cancel/recast, restart, wrong-build fail-closed, zero-file checks, uninstall).
3. tester/user: record the in-game resource budget (version-guard startup cost, memory delta, no persistent thread or steady handles, FPS impact).
4. orchestrator + security: review and approve the `request-git` for the dual-profile snapshot → commit + push; then update GitHub issues #2–#8 and milestones via approved `request-text`/API actions.
5. customer-advocate: final sign-off on the exact tested artifact + README/package; version-control: package only the consumer ASI (+ LICENSE/README, no diagnostics/INI/log) and prepare CI/release (issues #7–#8).

---

*Last updated: 2026-12-28 20:47 UTC (version-control agent)*
