# Project Status

> Live snapshot of the Crimson Desert Auto-Fishing project. Maintained by the
> version-control agent and updated at every milestone.

## Phase

**v0.1.0 — Research & binary verification (in progress — 1 of 2 issues closed)**

Repository bootstrap and web research are complete (issue #1 closed). The
binary-analysis agent is verifying RVAs, offsets, and the fishing state machine
against Crimson Desert build 2.07.03 (`CrimsonDesert.exe` 1.0.0.4090). See
[`research/RESEARCH_FINDINGS.md`](research/RESEARCH_FINDINGS.md) for the
research summary.

## Agent team

| Agent | Role | Status | Current task | Output |
| --- | --- | --- | --- | --- |
| Orchestrator | Plans, delegates, integrates, reports | Active | Coordinating v0.1.0; handing research to binary-analysis | Session plan, decisions |
| web-research | Public-source research (Nexus 3589, reference repo, build timeline) | Completed | Issue #1 closed | [`docs/research/RESEARCH_FINDINGS.md`](research/RESEARCH_FINDINGS.md) |
| binary-analysis | Verify RVAs, offsets, state machine on 2.07.03 / 1.0.0.4090 | Running | Issue #2 | Verified hook table (`analysis/`, git-ignored) |
| implementation | C++ ASI mod source | Queued | Blocked on #2 (verified offsets) | — |
| version-control | Git/GitHub, issues, STATUS.md, CI, releases | Active | Docs sync: research findings, close #1 | Issues #1–#8, commits, docs |
| verification | In-game smoke tests | Waiting | Issue #6 (v0.4.0) | — |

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

1. binary-analysis: complete issue #2 — verify `CheckSuccessCatchByFishing` (`0x14C1C00`), the 9 hook points, the state machine, and auto-cast feasibility on 2.07.03 / EXE 1.0.0.4090.
2. implementation: start issue #3 (core ASI) once #2 is verified.
3. version-control: sync progress at each milestone; update this file and issues; prepare CI (issue #7) and releases.
4. verification/user: run issue #6 smoke test on build 2.07.03 (EXE 1.0.0.4090).

---

*Last updated: 2026-12-28 20:45 UTC (version-control agent)*
