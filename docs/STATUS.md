# Project Status

> Live snapshot of the Crimson Desert Auto-Fishing project. Maintained by the
> version-control agent and updated at every milestone.

## Phase

**v0.1.0 — Research & binary verification (in progress)**

Repository bootstrap is complete: GitHub repository, labels, milestones, and
issues #1–#8 exist. The web-research and binary-analysis agents are gathering
and verifying the fishing hook points for game build 1.0.0.4090.

## Agent team

| Agent | Role | Status | Current task | Output |
| --- | --- | --- | --- | --- |
| Orchestrator | Plans, delegates, integrates, reports | Active | Coordinating v0.1.0 research phase | Session plan, decisions |
| web-research | Public-source research (Nexus 3589, reference repo, build timeline) | Active | Issue #1 | Research notes with citations |
| binary-analysis | Verify RVAs, offsets, state machine on 1.0.0.4090 | Active | Issue #2 | Verified hook table (`analysis/`, git-ignored) |
| version-control | Git/GitHub, issues, STATUS.md, CI, releases | Idle — bootstrap done | Issue #7 queued for v0.4.0 | Repo, issues #1–#8, docs skeleton |
| implementation | C++ ASI mod source | Waiting | Blocked on #2 (verified offsets) | — |
| verification | In-game smoke tests | Waiting | Issue #6 (v0.4.0) | — |

## GitHub milestones

| Milestone | GitHub milestone | Issues | Status |
| --- | --- | --- | --- |
| v0.1.0 — Research & binary verification | [#1](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/1) | #1, #2 | In progress |
| v0.2.0 — Core mod implementation | [#2](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/2) | #3, #4 | Pending |
| v0.3.0 — Full auto-fishing & configuration | [#3](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/3) | #5 | Pending |
| v0.4.0 — Validation & release packaging | [#4](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/4) | #6, #7 | Pending |
| v1.0.0 — Nexus Mods release | [#5](https://github.com/Irutar/crimson-desert-auto-fishing/milestone/5) | #8 | Pending |

## Open issues

| # | Title | Labels | Milestone | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| [#1](https://github.com/Irutar/crimson-desert-auto-fishing/issues/1) | Research Nexus mod 3589, reference repo, and game build timeline | `research` | v0.1.0 | web-research | In progress |
| [#2](https://github.com/Irutar/crimson-desert-auto-fishing/issues/2) | Verify fishing RVAs, offsets, and state machine in CrimsonDesert.exe 1.0.0.4090 | `binary-analysis` | v0.1.0 | binary-analysis | In progress |
| [#3](https://github.com/Irutar/crimson-desert-auto-fishing/issues/3) | Implement core AutoFishing ASI: skip reel minigame after hook | `implementation` | v0.2.0 | implementation | Blocked on #2 |
| [#4](https://github.com/Irutar/crimson-desert-auto-fishing/issues/4) | Add version guard, INI config, and logging | `implementation` | v0.2.0 | implementation | Pending |
| [#5](https://github.com/Irutar/crimson-desert-auto-fishing/issues/5) | Add optional full auto-cast/auto-hook mode | `implementation` | v0.3.0 | implementation | Pending |
| [#6](https://github.com/Irutar/crimson-desert-auto-fishing/issues/6) | In-game smoke test & validation checklist for build 1.0.0.4090 | `verification` | v0.4.0 | verification / user | Pending |
| [#7](https://github.com/Irutar/crimson-desert-auto-fishing/issues/7) | Add CI build workflow and release packaging | `version-control` | v0.4.0 | version-control | Pending |
| [#8](https://github.com/Irutar/crimson-desert-auto-fishing/issues/8) | Nexus Mods publication (manual via user account/API key) | `release` | v1.0.0 | release (orchestrator + user) | Pending |

## Completed milestones / log

- **2026-12-28 — Repository bootstrap (v0.1.0 groundwork, version-control):**
  - Created public GitHub repo `Irutar/crimson-desert-auto-fishing` (default branch `main`) with topics `crimson-desert`, `crimson-desert-mods`, `autofishing`, `asi-loader`, `minhook`.
  - Created labels (`research`, `binary-analysis`, `implementation`, `verification`, `release`, `version-control`) and 5 milestones (v0.1.0–v1.0.0).
  - Created issues #1–#8 with owners, checklists, labels, and milestones.
  - Initialized git on `main`, vendored MinHook in `third_party/minhook` (nested `.git` removed), added MIT `LICENSE`, `THIRD_PARTY_NOTICES.md`, `README.md`, docs, issue templates, `.gitignore`, and `scripts/sync-progress.ps1`.
  - Initial commit pushed to `origin/main`.

## Next steps

1. web-research: complete issue #1 (Nexus 3589, reference repo, build timeline).
2. binary-analysis: complete issue #2 (verified RVAs, offsets, state machine) and report auto-cast feasibility.
3. implementation: start issue #3 (core ASI) once #2 is verified.
4. version-control: sync progress at each milestone; update this file and issues; prepare CI (issue #7) and releases.
5. verification/user: run issue #6 smoke test on build 1.0.0.4090.

---

*Last updated: 2026-12-28 20:35 +01:00 (version-control agent)*
