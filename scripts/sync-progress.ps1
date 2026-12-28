<#
.SYNOPSIS
Commits all changes in the AutoFishing workspace and pushes them to origin/main.

.DESCRIPTION
Standard way to persist progress from any agent session:
  1. git add -A
  2. git commit with the given message plus the Co-authored-by trailer
  3. git push origin main
Prints the resulting commit hash.

.PARAMETER Message
Commit message (required).

.EXAMPLE
.\scripts\sync-progress.ps1 -Message "feat: add core hook skeleton"
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$Message
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$trailer = 'Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>'

& git -C $repoRoot add -A
if ($LASTEXITCODE -ne 0) { throw "git add failed with exit code $LASTEXITCODE" }

$status = & git -C $repoRoot status --porcelain
if ($status) {
    & git -C $repoRoot commit -m $Message -m $trailer
    if ($LASTEXITCODE -ne 0) { throw "git commit failed with exit code $LASTEXITCODE" }
    Write-Output "Committed: $Message"
} else {
    Write-Output 'No working tree changes to commit.'
}

& git -C $repoRoot push origin main
if ($LASTEXITCODE -ne 0) { throw "git push failed with exit code $LASTEXITCODE" }

$hash = (& git -C $repoRoot rev-parse HEAD).Trim()
Write-Output "HEAD: $hash"
Write-Output "Pushed to origin/main."
