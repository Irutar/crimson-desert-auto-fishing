<#
.SYNOPSIS
Commits all changes in the AutoFishing workspace and pushes them to origin/main,
enforcing the security gate (docs/security/SECURITY_POLICY.md) fail-closed.

.DESCRIPTION
Standard way to persist progress from any agent session:
  1. git add -A
  2. verify the staged tree against an APPROVED security record
     (security_gate.py verify-git --staged) before creating a commit
  3. git commit with the given message plus the Co-authored-by trailer
  4. verify the commit being pushed - exact tree and commit message - against
     the APPROVED security record (security_gate.py verify-git --commit HEAD)
  5. git push origin main
Prints the resulting commit hash.

Nothing is committed or pushed without a valid APPROVED record. If the gate
helper or Python cannot be found, or verification fails, the script exits with
code 1; a local commit created before a failed post-commit check is rolled
back (soft reset) so an unapproved commit is never left behind or pushed.

The gate helper is located through $env:AF_SECURITY_DIR (a directory that
contains security_gate.py) or, when unset, by searching
%USERPROFILE%\.copilot\session-state\*\files\security\security_gate.py and
taking the most recently updated match.

.PARAMETER Message
Commit message (required). Must match the commit message recorded in the
approved gate request (including the Co-authored-by trailer).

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

function Stop-WithError {
    param([Parameter(Mandatory = $true)][string]$Reason)
    Write-Output "sync-progress: FAILED: $Reason"
    exit 1
}

function Find-SecurityGate {
    if ($env:AF_SECURITY_DIR) {
        $candidate = Join-Path $env:AF_SECURITY_DIR 'security_gate.py'
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
        return $null
    }
    $stateRoot = Join-Path $env:USERPROFILE '.copilot\session-state'
    if (-not (Test-Path -LiteralPath $stateRoot)) { return $null }
    $candidates = @()
    foreach ($dir in (Get-ChildItem -LiteralPath $stateRoot -Directory -ErrorAction SilentlyContinue)) {
        $candidate = Join-Path $dir.FullName 'files\security\security_gate.py'
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            $candidates += Get-Item -LiteralPath $candidate
        }
    }
    if ($candidates.Count -eq 0) { return $null }
    return ($candidates | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1).FullName
}

function Find-Python {
    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCmd) { return @{ File = $pythonCmd.Source; Prefix = @() } }
    $pyCmd = Get-Command py -ErrorAction SilentlyContinue
    if ($pyCmd) { return @{ File = $pyCmd.Source; Prefix = @('-3') } }
    return $null
}

$gate = Find-SecurityGate
if (-not $gate) {
    Stop-WithError 'security gate: security_gate.py not found (set AF_SECURITY_DIR); nothing was committed or pushed.'
}
$python = Find-Python
if (-not $python) {
    Stop-WithError 'security gate: Python not found; cannot run the gate verifier; nothing was committed or pushed.'
}

$addOutput = & git -C $repoRoot add -A 2>&1
$addExit = $LASTEXITCODE
$addOutput | ForEach-Object { Write-Output "$_" }
if ($addExit -ne 0) { Stop-WithError "git add failed with exit code $addExit" }

$status = & git -C $repoRoot status --porcelain
if ($LASTEXITCODE -ne 0) { Stop-WithError 'git status failed.' }

$committed = $false
if ($status) {
    $stagedGateArgs = @($python.Prefix) + @($gate, 'verify-git', '--repo', $repoRoot, '--staged')
    $stagedOutput = & $python.File @stagedGateArgs 2>&1
    $stagedExit = $LASTEXITCODE
    $stagedOutput | ForEach-Object { Write-Output "$_" }
    if ($stagedExit -ne 0) {
        Stop-WithError 'security gate: staged tree has no valid APPROVED record. Request review (security_gate.py request-git) and retry; nothing was committed or pushed.'
    }

    $commitOutput = & git -C $repoRoot commit -m $Message -m $trailer 2>&1
    $commitExit = $LASTEXITCODE
    $commitOutput | ForEach-Object { Write-Output "$_" }
    if ($commitExit -ne 0) { Stop-WithError "git commit failed with exit code $commitExit" }
    $committed = $true
    Write-Output "Committed: $Message"
} else {
    Write-Output 'No working tree changes to commit.'
}

$commitGateArgs = @($python.Prefix) + @($gate, 'verify-git', '--repo', $repoRoot, '--commit', 'HEAD')
$verifyOutput = & $python.File @commitGateArgs 2>&1
$verifyExit = $LASTEXITCODE
$verifyOutput | ForEach-Object { Write-Output "$_" }
if ($verifyExit -ne 0) {
    if ($committed) {
        Write-Output 'Security gate rejected the new commit; rolling it back locally (soft reset, nothing was pushed).'
        & git -C $repoRoot rev-parse --verify --quiet 'HEAD~1' | Out-Null
        if ($LASTEXITCODE -eq 0) {
            & git -C $repoRoot reset --soft 'HEAD~1' 2>&1 | ForEach-Object { Write-Output "$_" }
        } else {
            & git -C $repoRoot update-ref -d HEAD 2>&1 | ForEach-Object { Write-Output "$_" }
        }
    }
    Stop-WithError 'security gate: HEAD commit (tree or commit message) is not covered by a valid APPROVED record; nothing was pushed.'
}

$pushOutput = & git -C $repoRoot push origin main 2>&1
$pushExit = $LASTEXITCODE
$pushOutput | ForEach-Object { Write-Output "$_" }
if ($pushExit -ne 0) { Stop-WithError "git push failed or was blocked (exit code $pushExit); see output above." }

$hash = (& git -C $repoRoot rev-parse HEAD).Trim()
Write-Output "HEAD: $hash"
Write-Output 'Pushed to origin/main.'
