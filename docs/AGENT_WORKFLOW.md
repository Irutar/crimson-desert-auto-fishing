# Agent Workflow

This project is developed by a team of cooperating AI agents orchestrated from a
single VS Code Agents window session. This document describes who does what,
how work is tracked, and how progress is persisted.

## Roles

| Agent | Responsibility |
| --- | --- |
| **Orchestrator** | Owns the plan, delegates work, resolves conflicts, makes final decisions, and reports to the user. |
| **web-research** | Researches public sources: Nexus Mods mod 3589, the necroin reference repo, ASI loader conventions, and the Crimson Desert build timeline (issue #1). |
| **binary-analysis** | Independently verifies RVAs, offsets, byte signatures, hook points, and the fishing state machine against `CrimsonDesert.exe` 1.0.0.4090 (issue #2). Scratch notes live in `analysis/` (git-ignored). |
| **implementation** | Writes the C++ ASI mod source from verified findings only (issues #3–#5). |
| **version-control** | Owns Git, the GitHub repository, issues/milestones, `docs/STATUS.md`, CI, release packaging, tags, and changelogs. |
| **customer-advocate** | Product challenger: reviews every customer-visible option, file, hotkey, indicator, disk write, and packaging change for necessity, resource cost, and UX; can veto a consumer release until findings are fixed or explicitly accepted by the user/orchestrator; owns [`docs/product/CUSTOMER_REVIEW.md`](product/CUSTOMER_REVIEW.md). |
| **verification** | Runs the in-game smoke test checklist for build 1.0.0.4090 (issue #6). |

## Task tracking

- **SQLite task board** — the orchestrating session keeps a SQLite task board
  (`todos` and `todo_deps` tables) with one row per task (kebab-case id,
  gerund title, status: `pending` / `in_progress` / `done` / `blocked`) and
  explicit dependency rows. Agents pick tasks whose dependencies are all done
  and update statuses as work proceeds.
- **GitHub Issues** — durable, public tracking. Each workstream has an issue
  with a scope checklist, owner agent, and milestone; issues are closed when
  their definition of done is met. See [STATUS.md](STATUS.md) for the current
  table.
- **GitHub Milestones** — one per release phase: `v0.1.0` research & binary
  verification, `v0.2.0` core implementation, `v0.3.0` full auto-fishing &
  configuration, `v0.4.0` validation & release packaging, `v1.0.0` Nexus Mods
  release.
- **`docs/STATUS.md`** — human-readable live snapshot of phase, agent statuses,
  milestones, open issues, completed work, and next steps.

## Observing subagents

- **Live side-by-side columns:** the VS Code Agents window shows the
  orchestrator and every running subagent in parallel columns, so progress is
  visible while agents work.
- **On-demand status tables:** the orchestrator can render a status table
  (agent, state, current task, output) into the chat at any time.
- **Durable tracking:** GitHub Issues, Milestones, and `docs/STATUS.md` remain
  the source of truth after a session ends.

## Live session dashboard

A session-local dashboard visualizes the agent team at <http://127.0.0.1:8765/>:

- Radial orchestrator graph built by reading the session's `events.jsonl` event log
- Auto-refreshes every 1.5 seconds
- Click a node to see that agent's token breakdown

To stop an agent during a run, the user tells the orchestrator `kill <agent-name>`.

## Security gate (all outbound actions)

Nothing leaves this machine — GitHub, Nexus Mods, or any other external
system — without a content-bound approval from the Security Reviewer. The full
policy is [`docs/security/SECURITY_POLICY.md`](security/SECURITY_POLICY.md);
the helper is `security_gate.py` in the session security directory
(`%USERPROFILE%\.copilot\session-state\<session>\files\security`, overridable
with `$env:AF_SECURITY_DIR`).

This covers **every** Git, GitHub, and Nexus Mods action: commit + push, tag,
force-push, history rewrites, issue/comment/PR/release create or edit, any
GitHub API write, and Nexus Mods page edits or uploads.

Standard flow — request → security verdict → orchestrator verify → push:

1. **Prepare + request (requester):** make the change, `git add -A`, then
   `security_gate.py request-git --repo . --requested-by <agent> --purpose "..."`
   with the full intended commit message including the trailer. For issues,
   comments, PRs, releases, or Nexus text use `request-text --file <draft>`
   against the exact UTF-8 draft (no BOM).
2. **Verdict (Security Reviewer):** the reviewer records `APPROVED` or
   `REJECTED` for that exact snapshot (`record-approval`). No agent may
   self-approve, and a chat statement is never approval.
3. **Verify (Orchestrator):** immediately before acting, the orchestrator runs
   `security_gate.py verify-git --repo . --staged` (before commit),
   `verify-git --repo . --commit <sha>` (before push), or
   `verify-text --file <draft>` (before posting) and reads the approval record.
4. **Execute** only the verified snapshot — no edits in between.

No approval = no push, post, or upload. Any change after approval (one file
byte, the commit message, a draft character) invalidates it: new snapshot →
new request. A `REJECTED` verdict goes back to the owning agent for fixes and
a fresh request. History rewrites and force-pushes are outbound actions too and
need their own approval. A pre-push hook (`.git/hooks/pre-push`, local only)
re-runs `verify-git --commit <sha>` and blocks unapproved pushes as defense in
depth — never bypass it with `--no-verify`.

## Persisting progress

`scripts/sync-progress.ps1` is the standard way to commit and push progress
from any agent:

```powershell
.\scripts\sync-progress.ps1 -Message "feat: describe change"
```

The script enforces the security gate fail-closed and then:

1. stages everything (`git add -A`);
2. runs `security_gate.py verify-git --staged` and aborts **without
   committing** unless the staged tree has a valid `APPROVED` record;
3. commits with the message plus the required `Co-authored-by: Copilot` trailer;
4. re-runs `verify-git --commit HEAD` (exact tree and commit message); if that
   fails the local commit is rolled back (soft reset) and nothing is pushed;
5. pushes `origin main` and prints the commit hash.

It locates `security_gate.py` via `$env:AF_SECURITY_DIR` (a directory
containing the helper) or, when unset, the most recently updated
`%USERPROFILE%\.copilot\session-state\*\files\security\security_gate.py`. If
the helper or Python cannot be found the script fails closed (exit code 1):
nothing is committed or pushed. `-Message` must match the commit message of
the approved request. Git-ignored paths (`ref/`, `analysis/`, `build/`,
`dist/`, logs, binaries, archives, secrets) never leave this machine.

Rules for every agent:

- Never commit `ref/`, `analysis/`, build outputs, binaries, archives, logs, or secrets.
- Never modify other agents' source files, game files, or other mods in `bin64`.
- Never push, post, or upload without an `APPROVED` security record for the exact snapshot.
- Keep issue checklists and `docs/STATUS.md` current as milestones complete.
- Every commit carries the `Co-authored-by` trailer.

## Consumer release gate

Every customer-visible change — options, files, hotkeys, indicators, log files
or other disk writes, packaging, and consumer README/release notes — must pass
the customer-advocate review recorded in
[`docs/product/CUSTOMER_REVIEW.md`](product/CUSTOMER_REVIEW.md). The advocate
may veto a consumer release until findings are fixed or explicitly accepted by
the user/orchestrator. The consumer build is zero-config, zero-log, one file
(`CrimsonDesertAutoFishing.asi`) with automatic activation and logging compiled
out; the separate diagnostics/test build lives under `dist\diagnostics\` and is
not part of the consumer download. A consumer release requires the release gate
checklist in that review to be satisfied and signed off.

## Version policy and release flow

**Version policy:** the mod version mirrors the supported Crimson Desert game
build (`kModVersion` in `src\common.h`; `2.07.03` = game build 2.07.03 / EXE
1.0.0.4090). Future releases are numbered after the game build they were
verified against; a game patch requires a new release with re-verified offsets.

**Release automation — Option B, GitHub Actions (decided 2026-12-29):**
`.github/workflows/release.yml` automates future game-build releases
(`v<game-build>` tags): build both profiles on `windows-latest`, run the
offline checks, package both consumer-only archives (DMM + manual via
`scripts\package-release.ps1` — never diagnostics, INI, logs, or Nexus
artwork), create the GitHub Release with notes/assets, and upload both archives
to Nexus Mods mod `5297` (existing files `8741049` DMM / `8741064` manual) as
new file versions via `Nexus-Mods/upload-action`. A manual `workflow_dispatch`
build-only dry run exists without secrets. Full policy, setup steps, and the
tag procedure: [`RELEASE_AUTOMATION.md`](RELEASE_AUTOMATION.md) and
[`security/SECURITY_POLICY.md`](security/SECURITY_POLICY.md) §13.

- **Security gate stays:** the tag push is still an outbound action with a
  content-bound `APPROVED` `request-git` record verified by the orchestrator;
  the approved `v*` tag push authorizes the workflow's GitHub Release + Nexus
  file-version upload for that exact source + workflow commit as a
  pre-approved egress channel (§13).
- **Secret handling:** `NEXUS_API_KEY` exists only as an encrypted GitHub
  Environment secret in the protected environment `nexus-release` (tag rule
  `v*`), added/rotated manually by the user; never in the repo/chat/logs, and
  never shared with or read by an agent.
- **Workflow integrity:** workflow + every action pinned by full commit SHA;
  least-privilege permissions (`contents: write` only in the GitHub-release
  job); no untrusted input in shell; workflow/pin changes are release-gated
  content.
- **Historical:** v2.07.03 and the initial Nexus page/first files were created
  manually under the prior policy (Nexus v3 API cannot create a mod page, page
  images, permissions, or the first file; browser automation is prohibited by
  Nexus ToS). Manual upload by the user remains the fallback.

**Release steps (automatic path):**

1. Customer-advocate sign-off is recorded for the consumer package and README;
   implementation and verification issues for the milestone are closed.
2. Bump `kModVersion` to the game build, update `CHANGELOG.md`,
   `docs/releases/<version>.md`, version pins/tests, and `docs/STATUS.md`; run
   local build + checks + `scripts\package-release.ps1` and the user in-game
   test on the exact consumer artifact. Optionally run the workflow's
   `workflow_dispatch` dry run on `main` to validate the pipeline; published
   release-body checksums are generated by the workflow from the exact uploaded
   artifacts at tag time (a static Checksums block in the repo release notes is
   stripped — see `RELEASE_AUTOMATION.md`).
3. Commit the release content to `main` through the security gate
   (`request-git` → `APPROVED` → orchestrator verify; see
   `scripts\sync-progress.ps1`).
4. Create the annotated tag `v<version>` on the approved release commit; gate
   the tag push (`request-git` + orchestrator `verify-git --commit <sha>`);
   `git push origin v<version>` (pre-push hook active — never `--no-verify`).
5. GitHub Actions runs automatically: build → checks → package → GitHub
   Release → Nexus file-version upload. Verify the Actions run, GitHub assets/
   checksums, and Nexus mod `5297` file versions; record the result in
   `docs/STATUS.md` via an approved commit.
