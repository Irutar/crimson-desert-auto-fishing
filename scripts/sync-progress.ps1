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

# git writes progress and diagnostics to stderr (e.g. "Everything up-to-date").
# In Windows PowerShell 5.1, $ErrorActionPreference = 'Stop' would turn those
# lines into terminating NativeCommandErrors, so failures are detected via
# explicit $LASTEXITCODE checks instead.
$ErrorActionPreference = 'Continue'
$repoRoot = Split-Path -Parent $PSScriptRoot
$trailer = 'Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>'

$addOutput = & git -C $repoRoot add -A 2>&1
$addExit = $LASTEXITCODE
$addOutput | ForEach-Object { Write-Output "$_" }
if ($addExit -ne 0) { throw "git add failed with exit code $addExit" }

$status = & git -C $repoRoot status --porcelain
if ($LASTEXITCODE -ne 0) { throw 'git status failed.' }

if ($status) {
    $commitOutput = & git -C $repoRoot commit -m $Message -m $trailer 2>&1
    $commitExit = $LASTEXITCODE
    $commitOutput | ForEach-Object { Write-Output "$_" }
    if ($commitExit -ne 0) { throw "git commit failed with exit code $commitExit" }
    Write-Output "Committed: $Message"
} else {
    Write-Output 'No working tree changes to commit.'
}

$pushOutput = & git -C $repoRoot push origin main 2>&1
$pushExit = $LASTEXITCODE
$pushOutput | ForEach-Object { Write-Output "$_" }
if ($pushExit -ne 0) { throw "git push failed with exit code $pushExit" }

$hash = (& git -C $repoRoot rev-parse HEAD).Trim()
Write-Output "HEAD: $hash"
Write-Output 'Pushed to origin/main.'
