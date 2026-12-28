<#
.SYNOPSIS
Builds and verifies the consumer-only release archives (manual ZIP + DMM ZIP) for
Crimson Desert Auto-Fishing.

.DESCRIPTION
Packages the consumer release from an existing dual-profile build. Fail-closed:
any inconsistency stops with exit code 1 and no partial output is kept.

Two archives are produced; both contain the same consumer
CrimsonDesertAutoFishing.asi at the archive ROOT (no enclosing folder):

  * DMM (Definitive Mod Manager, Nexus Mods mod 633) archive:
      CrimsonDesertAutoFishing-<version>-DMM.zip
      CrimsonDesertAutoFishing.asi
      CrimsonDesertAutoFishing-LICENSE.txt
      CrimsonDesertAutoFishing-THIRD_PARTY_NOTICES.txt
    Pure ASI add-on layout: no manifest/modinfo.json, no INI/log/diagnostics,
    and the optional docs are prefixed with the mod name to avoid flat-library
    collisions.

  * Manual-install archive:
      CrimsonDesertAutoFishing-<version>.zip
      CrimsonDesertAutoFishing.asi
      README.md
      LICENSE
      THIRD_PARTY_NOTICES.md
      CHANGELOG.md

Steps:
  1. Derive the mod version from src\common.h (kModVersion) and verify it
     matches -Version (format X.Y.Z; the version mirrors the supported game build).
  2. Verify dist\CrimsonDesertAutoFishing.asi exists, is non-empty, and matches
     -ExpectedConsumerSha256. Compute its size and SHA-256.
  3. Verify the dist\ root holds ONLY the consumer ASI (no stray INI/log/other
     files; diagnostics/, nexus/ and release/ live in subdirectories).
  4. Verify CHANGELOG.md contains a "## <version>" section.
  5. Create both archives with ONLY the entries listed above (flat at root).
  6. Re-open each archive and verify the exact entry set (no folders, no
     manifest/modinfo.json, no diagnostics/INI/log/nexus/scripts/source), entry
     sizes, and the ASI hash inside the archive.
  7. Write <archive>.sha256 for both archives and the JSON manifest
     dist\release\<version>.sha256.json covering both.

.PARAMETER Version
Expected mod version (X.Y.Z). Defaults to the pinned release version below
(2.07.03) and must match src\common.h kModVersion. Pass '' to skip the match
check when packaging a future build.

.PARAMETER ExpectedConsumerSha256
Pinned SHA-256 (64 hex characters) for dist\CrimsonDesertAutoFishing.asi.
Defaults to the pinned release hash below; the script fails closed on any
mismatch. Pass '' to skip the pin only for an explicitly approved new build.

.EXAMPLE
.\scripts\package-release.ps1

.EXAMPLE
.\scripts\package-release.ps1 -Version 2.07.03 -ExpectedConsumerSha256 349D8BFC9C45C34EC1DC5858C370AE3193B98B847633B1D7613BAD618A300D2E
#>
[CmdletBinding()]
param(
    [string]$Version = '2.07.03',
    [string]$ExpectedConsumerSha256 = '349D8BFC9C45C34EC1DC5858C370AE3193B98B847633B1D7613BAD618A300D2E'
)

# PowerShell 5.1-safe error handling (no native commands are invoked).
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot

function Fail([string]$Message) {
    Write-Output "[FAIL] $Message"
    Write-Output 'RESULT: FAIL'
    exit 1
}

function Get-FileSha256([string]$Path) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $stream = [System.IO.File]::OpenRead($Path)
    try {
        $hash = $sha.ComputeHash($stream)
    } finally {
        $stream.Dispose()
        $sha.Dispose()
    }
    return ([System.BitConverter]::ToString($hash) -replace '-', '').ToUpperInvariant()
}

function Write-AsciiNoBom([string]$Path, [string]$Text) {
    $encoding = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, $Text, $encoding)
}

function Get-StreamSha256($Stream) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        return ([System.BitConverter]::ToString($sha.ComputeHash($Stream)) -replace '-', '').ToUpperInvariant()
    } finally {
        $sha.Dispose()
    }
}

# --- 1) Version from src\common.h -------------------------------------------------
$commonPath = Join-Path $repoRoot 'src\common.h'
if (-not (Test-Path -LiteralPath $commonPath -PathType Leaf)) {
    Fail "src\common.h not found: $commonPath"
}
$commonText = [System.IO.File]::ReadAllText($commonPath)
$versionMatch = [regex]::Match($commonText, 'kModVersion\s*=\s*"([^"]+)"')
if (-not $versionMatch.Success) {
    Fail 'could not find kModVersion in src\common.h'
}
$sourceVersion = $versionMatch.Groups[1].Value
if ($sourceVersion -notmatch '^\d+\.\d+\.\d+$') {
    Fail "src\common.h kModVersion is not X.Y.Z: '$sourceVersion'"
}
if ($Version) {
    if ($Version -notmatch '^\d+\.\d+\.\d+$') {
        Fail "-Version is not X.Y.Z: '$Version'"
    }
    if ($Version -ne $sourceVersion) {
        Fail "-Version '$Version' does not match src\common.h kModVersion '$sourceVersion'"
    }
}
$version = $sourceVersion
Write-Output "[PASS] version $version derived from src\common.h kModVersion"

# --- 2) Consumer artifact --------------------------------------------------------
$distDir = Join-Path $repoRoot 'dist'
$asiPath = Join-Path $distDir 'CrimsonDesertAutoFishing.asi'
if (-not (Test-Path -LiteralPath $asiPath -PathType Leaf)) {
    Fail "consumer artifact not found: dist\CrimsonDesertAutoFishing.asi (run scripts\build-mod.bat first)"
}
$asiInfo = Get-Item -LiteralPath $asiPath
if ($asiInfo.Length -le 0) {
    Fail 'consumer artifact is empty: dist\CrimsonDesertAutoFishing.asi'
}
$asiSize = [int64]$asiInfo.Length
$asiHash = Get-FileSha256 $asiPath
if ($ExpectedConsumerSha256) {
    $pinned = ($ExpectedConsumerSha256 -replace '\s', '').ToUpperInvariant()
    if ($pinned -notmatch '^[0-9A-F]{64}$') {
        Fail "ExpectedConsumerSha256 is not a 64-hex SHA-256: '$ExpectedConsumerSha256'"
    }
    if ($pinned -ne $asiHash) {
        Fail "consumer artifact hash mismatch: expected $pinned, got $asiHash"
    }
    Write-Output "[PASS] consumer artifact matches pinned SHA-256"
} else {
    Write-Output '[WARN] ExpectedConsumerSha256 pin skipped (empty) - only for an explicitly approved new build'
}
Write-Output "[PASS] consumer artifact: dist\CrimsonDesertAutoFishing.asi | $asiSize bytes | SHA-256 $asiHash"

# --- 3) dist\ root hygiene -------------------------------------------------------
$rootFiles = @(Get-ChildItem -LiteralPath $distDir -File -Force)
$stray = @($rootFiles | Where-Object { $_.Name -ne 'CrimsonDesertAutoFishing.asi' })
if ($stray.Count -gt 0) {
    Fail ("dist\ root contains unexpected files (only the consumer ASI is allowed): " + (($stray | ForEach-Object { $_.Name }) -join ', '))
}
if ($rootFiles.Count -ne 1) {
    Fail "dist\ root must contain exactly the consumer ASI (found $($rootFiles.Count) files)"
}
Write-Output '[PASS] dist\ root holds only the consumer ASI (no INI/log/diagnostics at root)'

# --- 4) CHANGELOG section --------------------------------------------------------
$changelogPath = Join-Path $repoRoot 'CHANGELOG.md'
if (-not (Test-Path -LiteralPath $changelogPath -PathType Leaf)) {
    Fail 'CHANGELOG.md not found'
}
$changelogText = [System.IO.File]::ReadAllText($changelogPath)
$changelogHeading = '(?m)^##\s+' + [regex]::Escape($version) + '(\s|$)'
if (-not [regex]::IsMatch($changelogText, $changelogHeading)) {
    Fail "CHANGELOG.md has no '## $version' section"
}
Write-Output "[PASS] CHANGELOG.md has a '## $version' section"

# --- 5) Archive specifications ---------------------------------------------------
$licensePath = Join-Path $repoRoot 'LICENSE'
$noticesPath = Join-Path $repoRoot 'THIRD_PARTY_NOTICES.md'
$readmePath = Join-Path $repoRoot 'README.md'

$archiveSpecs = @(
    [ordered]@{
        Profile = 'manual'
        File    = "CrimsonDesertAutoFishing-$version.zip"
        Notes   = 'manual install: ASI + README + LICENSE + THIRD_PARTY_NOTICES + CHANGELOG'
        Entries = @(
            [ordered]@{ Name = 'CrimsonDesertAutoFishing.asi'; Path = $asiPath },
            [ordered]@{ Name = 'README.md'; Path = $readmePath },
            [ordered]@{ Name = 'LICENSE'; Path = $licensePath },
            [ordered]@{ Name = 'THIRD_PARTY_NOTICES.md'; Path = $noticesPath },
            [ordered]@{ Name = 'CHANGELOG.md'; Path = $changelogPath }
        )
    },
    [ordered]@{
        Profile = 'dmm'
        File    = "CrimsonDesertAutoFishing-$version-DMM.zip"
        Notes   = 'DMM (Definitive Mod Manager) ASI add-on: ASI at root + prefixed license/notices; no manifest/modinfo.json'
        Entries = @(
            [ordered]@{ Name = 'CrimsonDesertAutoFishing.asi'; Path = $asiPath },
            [ordered]@{ Name = 'CrimsonDesertAutoFishing-LICENSE.txt'; Path = $licensePath },
            [ordered]@{ Name = 'CrimsonDesertAutoFishing-THIRD_PARTY_NOTICES.txt'; Path = $noticesPath }
        )
    }
)

foreach ($spec in $archiveSpecs) {
    foreach ($entry in $spec.Entries) {
        if (-not (Test-Path -LiteralPath $entry.Path -PathType Leaf)) {
            Fail "required release file missing for $($spec.File): $($entry.Name) ($($entry.Path))"
        }
    }
}

$releaseDir = Join-Path $distDir 'release'
if (-not (Test-Path -LiteralPath $releaseDir -PathType Container)) {
    New-Item -ItemType Directory -Path $releaseDir | Out-Null
}
$manifestPath = Join-Path $releaseDir "$version.sha256.json"

foreach ($spec in $archiveSpecs) {
    $zp = Join-Path $releaseDir $spec.File
    foreach ($stale in @($zp, "$zp.sha256")) {
        if (Test-Path -LiteralPath $stale -PathType Leaf) {
            Remove-Item -LiteralPath $stale -Force
        }
    }
}
if (Test-Path -LiteralPath $manifestPath -PathType Leaf) {
    Remove-Item -LiteralPath $manifestPath -Force
}

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$forbiddenEntry = '(?i)(^|/)(diagnostics|nexus|scripts|src|tests|tools|config)(/|$)|modinfo\.json$|manifest\.json$|\.(ini|log|png|svg|html|ps1|bat|dll|exe|lib|pdb|json)$'

$archiveRecords = @()
$summaryLines = @()

foreach ($spec in $archiveSpecs) {
    $zipName = $spec.File
    $zipPath = Join-Path $releaseDir $zipName
    $shaPath = "$zipPath.sha256"
    $entries = $spec.Entries

    # Build the ZIP
    $zipStream = [System.IO.File]::Open($zipPath, [System.IO.FileMode]::CreateNew)
    try {
        $archive = [System.IO.Compression.ZipArchive]::new($zipStream, [System.IO.Compression.ZipArchiveMode]::Create, $false)
        try {
            foreach ($entry in $entries) {
                [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                    $archive, $entry.Path, $entry.Name, [System.IO.Compression.CompressionLevel]::Optimal)
            }
        } finally {
            $archive.Dispose()
        }
    } catch {
        $zipStream.Dispose()
        if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force }
        Fail "failed to create ZIP ${zipName}: $($_.Exception.Message)"
    } finally {
        $zipStream.Dispose()
    }

    $zipInfo = Get-Item -LiteralPath $zipPath
    $zipHash = Get-FileSha256 $zipPath
    $expectedNames = @($entries | ForEach-Object { $_.Name })

    # Verify the archive (exact entry set, flat names, sizes, ASI hash, forbidden names)
    $readStream = [System.IO.File]::OpenRead($zipPath)
    try {
        $readArchive = [System.IO.Compression.ZipArchive]::new($readStream, [System.IO.Compression.ZipArchiveMode]::Read, $false)
        try {
            $actual = @{}
            foreach ($zipEntry in $readArchive.Entries) {
                $nm = $zipEntry.FullName
                if ($nm -match '[/\\]') {
                    Fail "ZIP $zipName contains a folder/enclosing path (flat root required): $nm"
                }
                if ($actual.ContainsKey($nm)) {
                    Fail "ZIP $zipName contains duplicate entry: $nm"
                }
                $actual[$nm] = [int64]$zipEntry.Length
            }
            foreach ($name in $expectedNames) {
                if (-not $actual.ContainsKey($name)) {
                    Fail "ZIP $zipName is missing expected entry: $name"
                }
            }
            foreach ($name in $actual.Keys) {
                if ($expectedNames -notcontains $name) {
                    Fail "ZIP $zipName contains unexpected entry: $name"
                }
                if ($name -match $forbiddenEntry) {
                    Fail "ZIP $zipName contains forbidden entry: $name"
                }
            }
            foreach ($entry in $entries) {
                $sourceSize = [int64](Get-Item -LiteralPath $entry.Path).Length
                if ($actual[$entry.Name] -ne $sourceSize) {
                    Fail "ZIP $zipName entry size mismatch for $($entry.Name): $($actual[$entry.Name]) != $sourceSize"
                }
            }
            $asiEntry = $readArchive.GetEntry('CrimsonDesertAutoFishing.asi')
            $entryStream = $asiEntry.Open()
            try {
                $entryHash = Get-StreamSha256 $entryStream
            } finally {
                $entryStream.Dispose()
            }
            if ($entryHash -ne $asiHash) {
                Fail "ASI inside $zipName does not match the consumer artifact: $entryHash != $asiHash"
            }
        } finally {
            $readArchive.Dispose()
        }
    } finally {
        $readStream.Dispose()
    }
    Write-Output "[PASS] $zipName verified: $($expectedNames.Count) flat entries, exact set, sizes, ASI hash; no folders/manifest/modinfo/INI/log/diagnostics/nexus/scripts"

    # Checksum sidecar
    Write-AsciiNoBom $shaPath ("{0}  {1}`n" -f $zipHash, $zipName)

    $entryRecords = @()
    foreach ($entry in $entries) {
        $entryRecords += [ordered]@{
            name       = $entry.Name
            size_bytes = [int64](Get-Item -LiteralPath $entry.Path).Length
            sha256     = (Get-FileSha256 $entry.Path)
        }
    }
    $archiveRecords += [ordered]@{
        profile    = $spec.Profile
        file       = $zipName
        size_bytes = [int64]$zipInfo.Length
        sha256     = $zipHash
        entries    = $entryRecords
    }
    $summaryLines += ("ARCHIVE [{0}]: dist\release\{1} | {2} bytes | SHA-256 {3}" -f $spec.Profile, $zipName, $zipInfo.Length, $zipHash)
    $summaryLines += ("SHA256 FILE: dist\release\{0}.sha256" -f $zipName)
    $summaryLines += 'Content:'
    foreach ($record in $entryRecords) {
        $summaryLines += ("  {0,-44} {1,8} B  {2}" -f $record.name, $record.size_bytes, $record.sha256)
    }
}

# --- 6) Manifest -----------------------------------------------------------------
$manifest = [ordered]@{
    mod_version  = $version
    game_build   = $version
    created_utc  = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
    consumer_asi = [ordered]@{
        source     = 'dist/CrimsonDesertAutoFishing.asi'
        size_bytes = $asiSize
        sha256     = $asiHash
    }
    archives     = $archiveRecords
    excluded     = @(
        'dist/diagnostics (diagnostics ASI + INI)',
        'dist/nexus (promotional artwork)',
        'config/',
        'scripts/',
        'src/',
        'tests/',
        'tools/',
        'third_party/'
    )
}
Write-AsciiNoBom $manifestPath (($manifest | ConvertTo-Json -Depth 8) + "`n")

# --- Summary ---------------------------------------------------------------------
Write-Output ''
foreach ($line in $summaryLines) { Write-Output $line }
Write-Output ''
Write-Output ("MANIFEST: dist\release\{0}.sha256.json" -f $version)
Write-Output 'RESULT: PASS'
