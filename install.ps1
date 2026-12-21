<#
.SYNOPSIS
  Games Academy (gsk-*) Skill Encyclopedia Installer for Windows PowerShell 5.1+
.DESCRIPTION
  Lists, installs, or uninstalls all gsk-* skills into a target project workspace
  (.agents/skills & .claude/skills) or global AI agent skill directories.
.EXAMPLE
  .\install.ps1 -List
  .\install.ps1 -Target "C:\path\to\my-game"
  .\install.ps1 -Global
  .\install.ps1 -Target "C:\path\to\my-game" -Uninstall
#>
param(
    [switch]$List,
    [string]$Target = "",
    [switch]$Global,
    [string]$Chapter = "",
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillsSrc = Join-Path $RepoRoot "skills"
$ManifestPath = Join-Path $RepoRoot "manifest.json"

if (-not (Test-Path $SkillsSrc)) {
    Write-Error "Skills directory not found at $SkillsSrc"
    exit 1
}

$skillDirs = Get-ChildItem -Path $SkillsSrc -Directory | Where-Object {
    $_.Name -like "gsk-*" -and (Test-Path (Join-Path $_.FullName "SKILL.md"))
} | Sort-Object Name

if ($Chapter -ne "" -and (Test-Path $ManifestPath)) {
    $manifest = Get-Content -Path $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $allowed = @()
    foreach ($ch in $manifest.chapters) {
        if ($ch.id -eq $Chapter -or $ch.id -like "$Chapter*") {
            $allowed += $ch.skills
        }
    }
    $skillDirs = $skillDirs | Where-Object { $allowed -contains $_.Name }
}

if ($List) {
    Write-Output "Games Academy Skills ($($skillDirs.Count)):"
    foreach ($d in $skillDirs) {
        Write-Output "  - $($d.Name)"
    }
    exit 0
}

$destRoots = @()
if ($Global) {
    $homeDir = $env:USERPROFILE
    $destRoots += (Join-Path $homeDir ".gemini\config\skills")
    $destRoots += (Join-Path $homeDir ".claude\skills")
    $destRoots += (Join-Path $homeDir ".agents\skills")
} elseif ($Target -ne "") {
    $destRoots += (Join-Path $Target ".agents\skills")
    $destRoots += (Join-Path $Target ".claude\skills")
} else {
    Write-Output "Specify -List, -Target <project_dir>, or -Global."
    exit 1
}

foreach ($root in $destRoots) {
    if ($Uninstall) {
        foreach ($d in $skillDirs) {
            $dst = Join-Path $root $d.Name
            if (Test-Path $dst) {
                Remove-Item -Path $dst -Recurse -Force
            }
        }
        Write-Output "Removed $($skillDirs.Count) gsk-* skills from $root"
    } else {
        if (-not (Test-Path $root)) {
            New-Item -ItemType Directory -Path $root -Force | Out-Null
        }
        foreach ($d in $skillDirs) {
            $dst = Join-Path $root $d.Name
            if (Test-Path $dst) {
                Remove-Item -Path $dst -Recurse -Force
            }
            Copy-Item -Path $d.FullName -Destination $dst -Recurse -Force
        }
        Write-Output "Installed $($skillDirs.Count) gsk-* skills to $root"
    }
}
