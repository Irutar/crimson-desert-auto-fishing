# Project Status

> Live snapshot of the Crimson Desert Auto-Fishing project. Maintained by the
> version-control agent and updated at every milestone.

## Phase

**v0.1.0 → v0.2.0 — implementation artifacts prepared; security gate remediation in progress**

Repository bootstrap and web research are complete (issue #1 closed). Source
code, config template, tests, and the build script exist in the working tree
and the local build artifact passed the automated checks (`tests/check_source.py`,
`tests/verify_artifact.py`), but nothing is committed or pushed yet: the first
security audit returned **REJECTED** and the repository is under the security
gate until the blocking findings (F1–F4) are remediated, re-reviewed, and
approved. The manual **in-game smoke test (issue #6) is pending the user**.
See [`research/RESEARCH_FINDINGS.md`](research/RESEARCH_FINDINGS.md) for the
research summary and [`security/SECURITY_POLICY.md`](security/SECURITY_POLICY.md)
for the outbound-action gate.

## Agent team

| Agent | Role | Status | Current task | Output |
| --- | --- | --- | --- | --- |
| Orchestrator | Plans, delegates, integrates, reports | Active | Coordinating security remediation; verifies gate approvals before egress | Session plan, gate verifications |
| web-research | Public-source research (Nexus 3589, reference repo, build timeline) | Completed | Issue #1 closed | [`docs/research/RESEARCH_FINDINGS.md`](research/RESEARCH_FINDINGS.md) |
| binary-analysis | Verify RVAs, offsets, state machine on 2.07.03 / 1.0.0.4090 | Delivered | Hook table verified for 2.07.03 (issue #2 still open on GitHub) | Analysis notes (`analysis/`, git-ignored) |
| implementation | C++ ASI mod source, config, tests, build script | Active | F3 build-script fix (env-driven `VCVARS64` / vswhere) | `src/`, `tests/`, `tools/`, `config/`, `scripts/build-mod.bat` (uncommitted) |
| security | Security Reviewer: audits snapshots, writes verdicts, owns gate helper + pre-push hook | Active | Baseline audit REJECTED; awaiting remediation request | Audit report, approval records (session security dir) |
| version-control | Git/GitHub, issues, STATUS.md, CI, releases | Active | F1 history rewrite done; F2/F4 fixes applied; staging + gate request next | Rewritten history, docs, `sync-progress.ps1` |
| verification | In-game smoke tests | Waiting | Issue #6 — pending user in-game test | — |

## Security gate

Policy: [`docs/security/SECURITY_POLICY.md`](security/SECURITY_POLICY.md) (v1.0) — every outbound action (commit + push, tags, force-push, history rewrite, GitHub API writes, Nexus uploads) needs a content-bound `APPROVED` record from the Security Reviewer, verified by the Orchestrator immediately before acting. `scripts/sync-progress.ps1` enforces it fail-closed (`verify-git --staged` before commit, `verify-git --commit HEAD` before push); the `.git/hooks/pre-push` hook re-checks every pushed commit.

**Baseline audit verdict: REJECTED** — request `req-20261228T200332Z-a71943ff` (snapshot `9a04db78…`). Remediation status of the blocking findings:

| ID | Finding | Owner | Status |
| --- | --- | --- | --- |
| F1 | Personal email in commit metadata | version-control + user | **Fixed locally** — repo-local noreply identity (`37962301+Irutar@users.noreply.github.com`), 3 commits rewritten (`6da7037→5c1ebb8`, `bbd80ec→92ed405`, `c7fd78d→edbad34`; trees/messages/dates unchanged), reflogs expired, dangling objects pruned; **force-push pending separate approval** |
| F2 | Incomplete `.gitignore` | version-control | **Fixed locally** — secrets/credentials/archives/binaries/IDE patterns added; `config/CrimsonDesertAutoFishing.ini` stays tracked |
| F3 | Machine-specific `E:\…\vcvars64.bat` path | implementation + version-control | **Fixed locally** — `scripts/build-mod.bat` is env/vswhere-driven; README build section now generic (`VCVARS64` env var or `vswhere`) |
| F4 | `sync-progress.ps1` did not consult the gate | version-control | **Fixed locally** — fail-closed `verify-git --staged` / `verify-git --commit HEAD`; workflow docs updated |

**Pending:** confirm build-script fix → stage full tree → `request-git` → Security Reviewer verdict → Orchestrator `verify-git` → commit + push (remote still serves the old history until the separately approved force-push). No outbound action until approval.

## GitHub milestones

| Milestone | GitHub milestone | Issues | Status |
| --- | --- | --- | --- |
| v0.1.0 — Research & binary verification | [#1](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/1) | #1 (closed), #2 (open) | In progress — 1/2 |
| v0.2.0 — Core mod implementation | [#2](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/2) | #3, #4 | Pending |
| v0.3.0 — Full auto-fishing & configuration | [#3](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/3) | #5 | Pending |
| v0.4.0 — Validation & release packaging | [#4](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/4) | #6, #7 | Pending |
| v1.0.0 — Nexus Mods release | [#5](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/5) | #8 | Pending |

## Open issues

| # | Title | Labels | Milestone | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| [#2](https://github.com/Irutar/crimson-desert-auto-fishing/issues/2) | Verify fishing RVAs, offsets, and state machine in CrimsonDesert.exe 1.0.0.4090 | `binary-analysis` | v0.1.0 | binary-analysis | Running |
| [#3](https://github.com/Irutar/crimson-desert-auto-fishing/issues/3) | Implement core AutoFishing ASI: skip reel minigame after hook | `implementation` | v0.2.0 | implementation | Blocked on #2 |
| [#4](https://github.com/Irutar/crimson-desert-auto-fishing/issues/4) | Add version guard, INI config, and logging | `implementation` | v0.2.0 | implementation | Pending |
| [#5](https://github.com/Irutar/crimson-desert-auto-fishing/issues/5) | Add optional full auto-cast/auto-hook mode | `implementation` | v0.3.0 | implementation | Pending |
| [#6](https://github.com/Irutar/crimson-desert-auto-fishing/issues/6) | In-game smoke test & validation checklist for build 1.0.0.4090 | `verification` | v0.4.0 | verification / user | Pending |
| [#7](https://github.com/Irutar/crimson-desert-auto-fishing/issues/7) | Add CI build workflow and release packaging | `version-control` | v0.4.0 | version-control | Pending |
| [#8](https://github.com/Irutar/crimson-desert-auto-fishing/issues/8) | Nexus Mods publication (manual via user account/API key) | `release` | v1.0.0 | release (orchestrator + user) | Pending |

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

- **2026-12-28 — Security gate baseline + remediation (version-control + security):**
  - Baseline security audit (`req-20261228T200332Z-a71943ff`) returned **REJECTED** with blocking findings F1–F4 (commit email PII, `.gitignore`, machine-specific build path, ungated sync script); policy v1.0 adopted in `docs/security/SECURITY_POLICY.md`.
  - F1 fixed locally: repo-local noreply identity set (global config untouched); commits rewritten `6da7037→5c1ebb8`, `bbd80ec→92ed405`, `c7fd78d→edbad34` (author/committer email only; trees, messages, names, dates identical); reflogs expired and unreachable objects pruned; no personal email remains in any git object.
  - F2/F4 fixed locally: hardened `.gitignore`; `scripts/sync-progress.ps1` now verifies the staged tree and the commit via `security_gate.py` before pushing; `docs/AGENT_WORKFLOW.md` documents the gate for all Git/GitHub/Nexus actions.
  - No push yet: the staged snapshot must be re-requested, approved, and verified; history force-push needs its own approval.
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

1. orchestration/security: confirm the implementation build-script fix (F3) is complete; version-control stages the full tree and creates a `request-git` gate request.
2. security: review the staged snapshot (all files) and the F1 history-remediation manifest; record `APPROVED` (or `REJECTED` with findings).
3. orchestrator: `security_gate.py verify-git --staged` → commit via `scripts/sync-progress.ps1` → `verify-git --commit <sha>` → push; force-push the rewritten history only after its separate approval.
4. user: run the pending in-game smoke test on build 2.07.03 (EXE 1.0.0.4090) — issue #6 — and report results for the log.
5. version-control: after the approved push, update issue checklists (#2–#4), close verified issues, and prepare CI (issue #7) and release packaging.

---

*Last updated: 2026-12-28 20:15 UTC (version-control agent)*
