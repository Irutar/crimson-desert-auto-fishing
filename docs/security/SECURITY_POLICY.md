# Security Policy — Outbound Action Gate

**Version:** 1.1 (2026-12-29) — adds §13 (Approved GitHub Actions release
workflow, Option B) and aligns §2/§3/§5/§9/§12 with the user's decision.
**Scope:** Crimson Desert Auto-Fishing repository, its GitHub presence
(`Irutar/crimson-desert-auto-fishing`), and any Nexus Mods publication.

Nothing leaves this machine to GitHub, Nexus Mods, or any other external system
without a content-bound security review approval. Approvals are local records,
reviewed by the dedicated Security Reviewer, and independently verified by the
Orchestrator immediately before every outbound action.

## 1. Core rules

1. **No unapproved egress.** Every action that transmits content off this
   machine requires an `APPROVED` security record for the exact content
   snapshot (see §3 and §4).
2. **Content-bound approvals.** An approval covers one exact snapshot. Any
   change after approval — one character in a draft, one byte in a staged file,
   a changed commit message — produces a different snapshot and invalidates the
   approval automatically.
3. **Single reviewer.** Only the Security Reviewer (`reviewer: "security"`) may
   write verdicts. No agent may self-approve, reuse another snapshot's verdict,
   or treat a chat statement or plan as approval.
4. **Independent validation.** The Orchestrator must run the gate verifier and
   read the approval record itself immediately before the outbound action. It
   must never accept a claim of approval as proof.
5. **Rejections are normal.** A `REJECTED` verdict goes back to the owning
   agent; the agent fixes the findings and submits a new request for a new
   snapshot.

## 2. Roles

| Role | Owner | Responsibilities | Must not |
| --- | --- | --- | --- |
| **Security Reviewer** | dedicated security agent | Audit each requested snapshot; write `APPROVED`/`REJECTED` records; revoke approvals when needed; keep the gate helper and hook working | Modify implementation source/docs/tests/scripts; approve with open Critical/High findings; push, commit, or post externally |
| **Orchestrator** | orchestrating agent | Validate approvals with the gate verifier before acting; execute approved outbound actions; reject stale/unverifiable approvals; route rejected work back to the owning agent | Accept approval claims without running the verifier; edit approval records; bypass the gate or `--no-verify` |
| **Requester agents** | version-control, implementation, architect, tester, release, web-research, binary-analysis | Prepare the exact content; self-check for secrets/PII; run `git add -A` and the gate request command; apply fixes; resubmit | Call GitHub/Nexus write APIs or push directly; write or edit approval records; embed credentials |
| **User** | project owner | Owns GitHub/Nexus accounts and credentials; performs manual Nexus uploads (initial page/first file and any manual fallback); stores the Nexus API key as the encrypted GitHub Environment secret under §13 (Option B); makes final risk decisions | Share tokens/API keys with agents; ask agents to put credentials in files or expose secret values to any agent |

## 3. Actions that require approval

Every outbound action, including:

- **Git:** commit + push of any branch or tag, force-push, history rewrite
  (e.g. email/identity remediation), branch/tag creation on the remote.
- **GitHub:** issue or comment create/edit/delete, pull request create/edit,
  reviews, releases, tags, release-asset uploads, wiki edits, repository
  settings or workflow changes that publish content, any `POST`/`PATCH`/`PUT`/
  `DELETE` GitHub API call made on the user's behalf.
- **Nexus Mods:** mod page edits, descriptions, comments, file/release uploads,
  changelogs, images, any API write. Manual uploads by the user still use a
  reviewed, approved package and description.
- **Other egress:** any upload, paste, webhook, gist, CI artifact, or external
  service transmission.

Local work (reading files, running local checks, editing source) does not need
an approval. A local commit intended for push is prepared against an approved
staged tree and pushed only after the commit tree is re-verified.

**Approved automation exception (§13, Option B):** an approved `v*` tag push
authorizes the pinned GitHub Actions release workflow (`.github/workflows/`)
to create the GitHub Release for that exact tagged commit and to upload the two
consumer archives as a Nexus Mods file-version update via
`Nexus-Mods/upload-action`. That is a pre-approved egress channel scoped to the
tagged commit; the tag push itself still requires a normal `APPROVED` git
record, and every other outbound action remains individually gated.

## 4. Snapshot model

| Kind | Snapshot value | What it binds |
| --- | --- | --- |
| `git-tree` | 40-character SHA from `git write-tree` on the fully staged index | Exact file contents, names, and modes that will be committed. The request also records the full commit message and changed-file list; the verifier checks the commit message did not change. |
| `text` | SHA-256 of the exact UTF-8 draft bytes | Exact issue/comment/PR/release/Nexus text to be posted. No BOM, no NUL bytes; every byte counts. |

For `git-tree` requests the requester must run `git add -A` first. The gate
helper verifies there are no unstaged tracked changes and no untracked
non-ignored files, then computes `git write-tree`.

Records live outside the repository, in the session security directory:

```text
<session-security-dir>/
  security_gate.py
  requests/<request_id>.json
  approvals/<request_id>.json
  approvals/<request_id>.revocation.json   (optional revocation)
```

Default location: `%USERPROFILE%\.copilot\session-state\<session-id>\files\security`
(override with `--security-dir` or `AF_SECURITY_DIR`). Records are local-only
and are never committed or pushed.

### Request record

```json
{
  "request_id": "req-<UTC timestamp>-<random>",
  "requested_by": "version-control",
  "purpose": "why this outbound action is needed",
  "kind": "git-tree",
  "snapshot": "<git write-tree sha>",
  "commit_message": "<full intended commit message incl. trailer>",
  "changed_files": ["path/a", "path/b"],
  "created_at": "2026-12-28T21:00:00Z"
}
```

Extra fields (`changed_files_detail`, `base_commit`, `branch`, `file_count`,
`surface`, `draft_path`, `text_bytes`, `line_count`) are informational.

### Approval record

```json
{
  "request_id": "req-...",
  "verdict": "APPROVED",
  "snapshot": "<same snapshot as the request>",
  "reviewer": "security",
  "reviewed_at": "2026-12-28T21:05:00Z",
  "findings": [],
  "files_reviewed": 58
}
```

A verdict is valid only when: `verdict` is `APPROVED`; `reviewer` is
`security`; `snapshot` exactly matches the current snapshot; the matching
request exists with the same snapshot and kind; no revocation file exists;
`reviewed_at` is not earlier than `created_at`; and the record lists no
unresolved Critical/High/`blocking: true` finding. The gate helper cannot
record `APPROVED` while any such finding is present in `findings`.

## 5. Data that must never leave the machine

- **Credentials and secrets:** passwords, API keys, access tokens, session
  cookies, private keys, certificates, `.env*`, `.secrets/`, credential stores,
  authenticator secrets, webhook URLs. The GitHub token is obtained only in
  memory via `git credential fill` and is never echoed, logged, written to a
  file, or included in a draft. The Nexus Mods API key is user-managed: under
  §13 (Option B) the user stores it only as the encrypted GitHub Environment
  secret `NEXUS_API_KEY` in the protected environment `nexus-release`; the
  value is never committed, never written into workflow files/scripts/docs/
  logs/chat, never printed, and never shared with or read by any agent.
- **Personal data:** personal email addresses, full legal names unless the user
  explicitly chooses to publish them, phone numbers, home addresses, local
  Windows/Unix usernames and profile paths (e.g. `C:\Users\<name>`), personal
  machine-specific drive/install paths, private logs or screenshots.
- **Unwanted artifacts:** build outputs, `.asi`/`.dll`/`.exe` files, archives,
  logs, dependency caches, `dist/`, `build/`, `ref/`, `analysis/`, IDE/OS junk;
  game binaries or extracted game data; redistributed third-party mod binaries.
- **Anything the reviewer judges sensitive.** Redact at the source rather than
  relying on obscurity.

Legitimate third-party attribution emails already present in
`THIRD_PARTY_NOTICES.md` and `third_party/minhook/AUTHORS.txt` are public
upstream license content and are permitted.

## 6. Workflow

1. **Prepare and self-check (requester).**
   Run the relevant local tests and scan the content for secrets/PII. Ensure
   `.gitignore` covers artifacts. For git: `git add -A`, then confirm
   `git diff --quiet` and no untracked non-ignored files remain.
2. **Create request (requester).**

   ```powershell
   python <security-dir>\security_gate.py request-git --repo <repo> `
       --requested-by <agent> --purpose "<why>" --commit-message "<full message>"
   python <security-dir>\security_gate.py request-text --file <draft> `
       --requested-by <agent> --purpose "<why>" --surface issue|comment|pr|release|nexus
   ```

   The command prints `request_id` and `snapshot` and writes
   `requests/<request_id>.json`.
3. **Review (Security Reviewer).** Inspect the exact snapshot (not an earlier
   draft). Write the verdict:

   ```powershell
   python <security-dir>\security_gate.py record-approval --request-id <id> `
       --verdict APPROVED|REJECTED --reviewer security --files-reviewed <N> `
       --findings-file <findings.json>
   ```

   The helper refuses `APPROVED` while any Critical/High/blocking finding is
   present. `findings` entries should include severity, evidence `file:line`,
   and owning agent.
4. **Validate immediately before acting (Orchestrator).**

   ```powershell
   python <security-dir>\security_gate.py verify-git --repo <repo> --staged        # before commit
   python <security-dir>\security_gate.py verify-git --repo <repo> --commit <sha> # at push
   python <security-dir>\security_gate.py verify-text --file <draft>              # before posting
   ```

   Exit code 0 prints `SECURITY GATE PASS...`; any non-zero exit means **stop**
   — do not commit, push, post, or upload. The Orchestrator must confirm the
   printed `request_id` and snapshot and that the approval record matches.
5. **Execute the outbound action** only for the verified snapshot, with no
   edits in between. If a commit is created from the approved staged tree,
   re-run `verify-git --commit` before push.
6. **Any change after approval invalidates it.** Edit code, docs, commit
   message, or draft → new snapshot → new request → new review. A `REJECTED`
   verdict returns to the owning agent; fix the listed findings and submit a
   fresh request.
7. **Revocation.** The Security Reviewer may revoke an approval
   (`revoke --request-id <id> --reason "..."`); revoked approvals fail
   verification.

## 7. Verdict semantics

- **APPROVED** — the exact snapshot was reviewed and is permitted to leave the
  machine. Valid until the content changes, the commit message changes, or the
  approval is revoked. Never reuse for a different snapshot.
- **REJECTED** — the snapshot must not leave the machine. The record lists
  explicit findings (severity, evidence `file:line`, required fix, owning
  agent). The owner fixes the issues and resubmits.
- Open Critical/High/`blocking: true` findings always mean `REJECTED`.

## 8. Pre-push hook

A local Git hook is installed at `.git/hooks/pre-push` (canonical source copy:
`<security-dir>/pre-push.hook`; not tracked by git). For every non-delete ref
being pushed it runs:

```text
security_gate.py verify-git --repo <root> --commit <pushed sha> --hook
```

The hook:

- requires the working tree/index to be clean and the pushed commit message to
  match the approved request;
- fails closed (exit 1, blocking the push) when the approval is missing,
  rejected, revoked, for a different snapshot, or when Python/gate files are
  unavailable;
- works from Git Bash and Windows PowerShell 7 (`git push` invokes the hook via
  Git's bundled `sh`), discovering `python`/`py -3`/`python3`;
- has no bypass environment variable. `git push --no-verify` bypasses client
  hooks, so the Orchestrator's independent `verify-git` check remains
  mandatory; using `--no-verify` to skip a failed gate is a policy violation.

## 9. Credential handling

- **GitHub:** retrieve the token only in memory via `git credential fill`
  (`protocol=https`, `host=github.com`); never print, log, store, or paste it.
  No credentials in remotes, scripts, config files, environment files, issues,
  PRs, comments, or screenshots. Prefer Git Credential Manager.
- **Nexus Mods:** the account and API key are user-owned. Under §13 (Option B,
  2026-12-29) the user may store the API key as the encrypted GitHub
  Environment secret `NEXUS_API_KEY` on the protected environment
  `nexus-release`; only the pinned release workflow's publish job reads it
  there and hands it to `Nexus-Mods/upload-action` via environment, without
  echoing/logging it. The key value is never committed, never placed in
  repository files or workflow YAML, never printed, and never shared with or
  read by an agent. Manual upload by the user remains the fallback.
- **Suspected leak:** stop all egress, notify the user to rotate/revoke the
  credential immediately, record an incident note in the session security
  directory, purge the value from files/history with an approved remediation,
  and re-audit.

## 10. Pre-existing history

Commits and issues published before this policy are audited separately in the
session security directory. Findings in pre-existing history (for example
personal metadata in commit author fields) must be remediated with an approved
plan before any further outbound action. History rewrites and force-pushes are
themselves outbound actions subject to this gate.

## 11. Exceptions and amendments

- Only the user may waive a finding, and only for non-prohibited data. The
  waiver and rationale must be recorded in the session security directory;
  credentials, private keys, and other §5 secrets are never waivable.
- Changes to this policy follow the same review gate as other repository
  content.

## 12. Enforcement

- The Orchestrator verifies every approval independently; mismatch or missing
  record is treated as no approval and blocks the action.
- Any agent that pushes, posts, or uploads without a verified approval is
  stopped, its output is treated as unreviewed, and the incident is reported to
  the user.
- The Security Reviewer never edits implementation files; findings are routed
  to the owning agent (implementation, architect, tester, version-control, or
  orchestrator).
- The §13 approved release workflow is the only sanctioned automated outbound
  channel; it may run its publish job only from a gate-approved `v*` tag push.
  Modifying the workflow, its pinned action SHAs, its triggers/permissions, or
  the environment/secret configuration outside §13 requires a policy
  amendment and security review.

## 13. Approved GitHub Actions release workflow (Option B — 2026-12-29)

**Decision.** The user selected **Option B** for future release automation:
the repository's GitHub Actions release workflow
(`.github/workflows/release.yml`; operational details and pinned SHAs in
`docs/RELEASE_AUTOMATION.md`) builds, checks, packages, creates the GitHub
Release, and uploads the two consumer archives to Nexus Mods mod 5297 (DMM
file `8741049`, manual file `8741064`) as new file versions. This section is
the explicit scoped exception to the "manual-only Nexus" rule and to the
"each outbound action needs its own pre-execution approval" rule (§1/§3); the
user explicitly accepted the residual risk of storing the API key as an
encrypted GitHub secret.

**Approved channel — binding requirements:**

1. **Triggers.** Only `push` of tags matching `v*` (`refs/tags/v*`,
   `v<game-build>`), plus a **build-only** `workflow_dispatch` dry run that is
   secrets-free and has no publish/upload job path. No `pull_request`,
   `pull_request_target`, `issue_*`, `workflow_run`, scheduled, or branch-push
   trigger may reach the secret-bearing job.
2. **Protected environment.** The publish job declares
   `environment: nexus-release`. The GitHub Environment `nexus-release` is
   configured by the user with a **deployment tag rule `v*`**; required
   reviewers are optional (default off, user choice). The Nexus API key exists
   only as the environment secret `NEXUS_API_KEY` (encrypted on GitHub; added,
   rotated, and deleted manually by the user; never in repo/chat/logs/
   artifacts; never shared with or read by any agent). Adding any other secret
   to this workflow requires a §13 amendment.
3. **Pinning.** The workflow definition and **every** action it uses
   (`actions/*` and third-party actions such as `Nexus-Mods/upload-action` and
   the GitHub Release action) are pinned to a **full 40-hex commit SHA** (with
   an optional version comment). Floating refs (`@v4`, `@main`) are forbidden.
   Any change to the workflow file, triggers, permissions, or pinned SHAs is
   release-gated content and must be reviewed and approved like source code.
4. **Least privilege.** Workflow-level default `permissions: contents: read`;
   `contents: write` only in the job that publishes the GitHub Release/assets;
   no `packages`, `id-token`, `actions`, `deployments`, `issues`, or
   `pull-requests` write scopes unless explicitly added to this section. The
   Nexus secret is exposed only to the publish job/step that uploads files.
5. **No untrusted input in shell.** No `${{ }}` expression carrying
   issue/PR/commit/tag/dispatch-controlled text is interpolated into `run:`
   scripts; dispatch inputs (if any) are fixed enums/short validated strings;
   the workflow builds only the tagged commit of this repository; no PR/fork
   code runs in the environment/secret-bearing job. The secret is passed via
   environment/action input only and never echoed (`set -x` off around it,
   no debug printing).
6. **Fail closed.** The publish jobs run only after the build/check/package
   jobs pass; build uses the repository's own `scripts\build-mod.bat`, offline
   checks (`check_source`, `verify_artifact` consumer/diagnostics,
   `check_consumer_runtime`, `tests/test_extract_release_notes.py`), and
   `scripts\package-release.ps1`. The tag must match the version in
   `src\common.h` (`kModVersion`); packaging pins the consumer artifact hash
   and archive entry sets exactly as for a manual release; any mismatch stops
   before release/upload. The GitHub Release body's `## Checksums` section is
   generated by the workflow from the exact uploaded artifacts (any static
   `## Checksums` block in the release-notes doc is stripped — docs are not a
   published checksum source).
7. **Egress scope.** The publish job's only external network targets are the
   GitHub API (release/assets for this repository) and Nexus Mods upload
   endpoints. No telemetry, no other upload target, no downloaded untrusted
   scripts.
8. **Gate interaction.** A tag push remains an outbound action requiring an
   `APPROVED` `request-git` record verified by the Orchestrator; the gate
   record binds the exact tagged commit (source + workflow file). Pushing the
   approved tag authorizes the workflow's automatic GitHub Release + Nexus
   file-version upload **for that exact commit only** as a pre-approved egress
   channel. Any commit, tag, workflow, or pin change after approval needs a
   new gate record; a rejected/failed workflow run must not be re-run with
   changed inputs without a new approval.
9. **Setup ownership.** The user alone creates/configures the GitHub
   Environment `nexus-release`, adds the `NEXUS_API_KEY` secret, and sets the
   `v*` tag rule in the GitHub UI; agents never handle secret values or
   environment settings (setup steps: `docs/RELEASE_AUTOMATION.md`).

**Residual risk accepted by the user (Option B).** The API key leaves the
user's PC into GitHub's encrypted secret store. Mitigations above: tag-only
trigger, `v*` environment deployment rule, SHA-pinned actions, least-privilege
permissions, secret scoped to the publish step, never logged, manual rotation/
revocation by the user at any time (Nexus + GitHub settings). Key value
compromise response follows §9 (stop egress, rotate, incident note, re-audit).
