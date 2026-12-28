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

## Persisting progress

`scripts/sync-progress.ps1` is the standard way to commit and push progress
from any agent:

```powershell
.\scripts\sync-progress.ps1 -Message "feat: describe change"
```

It stages everything (`git add -A`), commits with the required
`Co-authored-by: Copilot` trailer, pushes `origin main`, and prints the commit
hash. Git-ignored paths (`ref/`, `analysis/`, `build/`, logs, binaries) never
leave this machine.

Rules for every agent:

- Never commit `ref/`, `analysis/`, build outputs, binaries, or logs.
- Never modify other agents' source files, game files, or other mods in `bin64`.
- Keep issue checklists and `docs/STATUS.md` current as milestones complete.
- Every commit carries the `Co-authored-by` trailer.

## Release flow

1. Implementation and verification issues for a milestone are closed.
2. `docs/STATUS.md` and `CHANGELOG.md` are updated.
3. A release commit is tagged (`vX.Y.Z`) and pushed; the CI build and GitHub
   Release are handled by the version-control agent.
4. The Nexus Mods upload is performed manually through the user account (issue #8).
