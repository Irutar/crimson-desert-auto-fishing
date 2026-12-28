# Security Policy — Outbound Action Gate

**Version:** 1.0 (2026-12-28)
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
| **User** | project owner | Owns GitHub/Nexus accounts and credentials; performs manual Nexus uploads; makes final risk decisions | Share tokens/API keys with agents; ask agents to put credentials in files |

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
  file, or included in a draft. The Nexus Mods API key is handled manually by
  the user only and is never given to an agent.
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
- **Nexus Mods:** the API key and account are user-only; uploads and keys are
  never handed to an agent.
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
