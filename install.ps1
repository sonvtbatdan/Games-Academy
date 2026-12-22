<#
.SYNOPSIS
  Games Academy (gsk-*) Multi-AI Skill Installer for Windows PowerShell 5.1+
.DESCRIPTION
  Installs Games Academy skills using the shared multi-AI standard (.agents/skills
  for Antigravity & OpenAI Codex, junctioned/mirrored to .claude/skills for Claude
  Code) with automatic .gsk_root / .gsk_academy_root discovery markers.

  Modes:
    -Mode router  (default for -Global and -Target): installs ONLY the 3 gateway
                  skills (gsk-router, gsk-wave-orchestrator, gsk-qa-autofix-gate)
                  so global context is never flooded with 41 skill descriptions.
    -Mode full    installs all 41 gsk-* skills (automatic when -Standalone is set).
.EXAMPLE
  .\install.ps1 -List
  .\install.ps1 -Global
  .\install.ps1 -Global -Mode full
  .\install.ps1 -Target "C:\path\to\my-game"
  .\install.ps1 -Target "C:\path\to\my-game" -Standalone
  .\install.ps1 -Target "C:\path\to\my-game" -Uninstall
#>
param(
    [switch]$List,
    [string]$Target = "",
    [switch]$Global,
    [ValidateSet("", "router", "full")]
    [string]$Mode = "",
    [string]$Chapter = "",
    [switch]$Standalone,
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Split-Path -Parent $MyInvocation.MyCommand.Path)).Path
$SkillsSrc = Join-Path $RepoRoot "skills"
$ManifestPath = Join-Path $RepoRoot "manifest.json"
$GatewaySkills = @("gsk-router", "gsk-wave-orchestrator", "gsk-qa-autofix-gate")

if (-not (Test-Path $SkillsSrc)) {
    Write-Error "Skills directory not found at $SkillsSrc"
    exit 1
}

function Write-Utf8NoBom {
    param([string]$Path, [string]$Text)
    $parent = Split-Path -Parent $Path
    if ($parent -and -not (Test-Path $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, $Text, $utf8NoBom)
}

function Test-IsReparsePoint {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return $false }
    $item = Get-Item -LiteralPath $Path -Force
    return (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0)
}

function Remove-PathSafe {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return }
    if (Test-IsReparsePoint -Path $Path) {
        # Unlink directory junction/symlink safely without deleting target contents
        [System.IO.Directory]::Delete($Path, $false)
    } else {
        Remove-Item -LiteralPath $Path -Recurse -Force
    }
}

function New-DirJunctionOrCopy {
    param([string]$LinkPath, [string]$TargetPath)
    $parent = Split-Path -Parent $LinkPath
    if ($parent -and -not (Test-Path $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    Remove-PathSafe -Path $LinkPath
    try {
        New-Item -ItemType Junction -Path $LinkPath -Target $TargetPath -Force | Out-Null
        return "junction"
    } catch {
        Copy-Item -Path $TargetPath -Destination $LinkPath -Recurse -Force
        return "copy"
    }
}

$allSkillDirs = Get-ChildItem -Path $SkillsSrc -Directory | Where-Object {
    $_.Name -like "gsk-*" -and (Test-Path (Join-Path $_.FullName "SKILL.md"))
} | Sort-Object Name

# Resolve effective mode
$effectiveMode = $Mode
if ($effectiveMode -eq "") {
    if ($Standalone) {
        $effectiveMode = "full"
    } else {
        $effectiveMode = "router"
    }
}

if ($List) {
    $displaySkills = $allSkillDirs
    if ($Chapter -ne "" -and (Test-Path $ManifestPath)) {
        $manifest = Get-Content -Path $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $allowed = @()
        foreach ($ch in $manifest.chapters) {
            if ($ch.id -eq $Chapter -or $ch.id -like "$Chapter*") {
                $allowed += $ch.skills
            }
        }
        $displaySkills = $displaySkills | Where-Object { $allowed -contains $_.Name }
    } elseif ($Mode -eq "router") {
        $displaySkills = $displaySkills | Where-Object { $GatewaySkills -contains $_.Name }
    }
    Write-Output "Games Academy Skills ($($displaySkills.Count)):"
    foreach ($d in $displaySkills) {
        $tag = if ($GatewaySkills -contains $d.Name) { " [gateway]" } else { "" }
        Write-Output "  - $($d.Name)$tag"
    }
    exit 0
}

$selectedSkills = $allSkillDirs
if ($Chapter -ne "" -and (Test-Path $ManifestPath)) {
    $manifest = Get-Content -Path $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $allowed = @()
    foreach ($ch in $manifest.chapters) {
        if ($ch.id -eq $Chapter -or $ch.id -like "$Chapter*") {
            $allowed += $ch.skills
        }
    }
    $selectedSkills = $allSkillDirs | Where-Object { $allowed -contains $_.Name }
} elseif (-not $Uninstall -and $effectiveMode -eq "router") {
    $selectedSkills = $allSkillDirs | Where-Object { $GatewaySkills -contains $_.Name }
} elseif ($Uninstall -and $Mode -eq "router") {
    $selectedSkills = $allSkillDirs | Where-Object { $GatewaySkills -contains $_.Name }
}

if ($Global) {
    $homeDir = $env:USERPROFILE
    # Canonical multi-AI global root (shared natively by Antigravity & OpenAI Codex; never duplicated to .gemini/config/skills)
    $agentsRoot = Join-Path $homeDir ".agents\skills"
    $claudeRoot = Join-Path $homeDir ".claude\skills"
    $academyMarker = Join-Path $agentsRoot ".gsk_academy_root"

    if ($Uninstall) {
        $removedAgents = 0
        $removedClaude = 0
        foreach ($d in $selectedSkills) {
            $dstClaude = Join-Path $claudeRoot $d.Name
            if (Test-Path -LiteralPath $dstClaude) {
                Remove-PathSafe -Path $dstClaude
                $removedClaude++
            }
            $dstAgents = Join-Path $agentsRoot $d.Name
            if (Test-Path -LiteralPath $dstAgents) {
                Remove-PathSafe -Path $dstAgents
                $removedAgents++
            }
        }
        if ($Mode -ne "router" -and (Test-Path -LiteralPath $academyMarker)) {
            Remove-Item -LiteralPath $academyMarker -Force
        }
        Write-Output "Removed $removedAgents gsk-* skills from $agentsRoot and $removedClaude from $claudeRoot"
        exit 0
    }

    if (-not (Test-Path $agentsRoot)) { New-Item -ItemType Directory -Path $agentsRoot -Force | Out-Null }
    if (-not (Test-Path $claudeRoot)) { New-Item -ItemType Directory -Path $claudeRoot -Force | Out-Null }

    $claudeLinkKind = "junction"
    foreach ($d in $selectedSkills) {
        $dstAgents = Join-Path $agentsRoot $d.Name
        Remove-PathSafe -Path $dstAgents
        Copy-Item -Path $d.FullName -Destination $dstAgents -Recurse -Force
        Write-Utf8NoBom -Path (Join-Path $dstAgents ".gsk_root") -Text $RepoRoot

        $dstClaude = Join-Path $claudeRoot $d.Name
        $claudeLinkKind = New-DirJunctionOrCopy -LinkPath $dstClaude -TargetPath $dstAgents
    }
    Write-Utf8NoBom -Path $academyMarker -Text $RepoRoot

    Write-Output "Installed $($selectedSkills.Count) gsk-* skills (Mode=$effectiveMode) to $agentsRoot"
    Write-Output "Mirrored to $claudeRoot via $claudeLinkKind (no duplication to ~/.gemini/config/skills)"
    Write-Output "Recorded academy root marker: $academyMarker -> $RepoRoot"
    exit 0
}

if ($Target -ne "") {
    if (-not (Test-Path $Target)) {
        if ($Uninstall) {
            Write-Output "Target directory does not exist: $Target"
            exit 0
        }
        New-Item -ItemType Directory -Path $Target -Force | Out-Null
    }
    $targetAbs = (Resolve-Path $Target).Path
    $targetAgents = Join-Path $targetAbs ".agents\skills"
    $targetClaude = Join-Path $targetAbs ".claude\skills"
    $targetMarker = Join-Path $targetAbs ".gsk_root"
    $standaloneRoot = Join-Path $targetAbs ".gsk_academy"

    if ($Uninstall) {
        if (Test-IsReparsePoint -Path $targetClaude) {
            Remove-PathSafe -Path $targetClaude
        } else {
            foreach ($d in $selectedSkills) {
                Remove-PathSafe -Path (Join-Path $targetClaude $d.Name)
            }
        }
        foreach ($d in $selectedSkills) {
            Remove-PathSafe -Path (Join-Path $targetAgents $d.Name)
        }
        if ($Mode -ne "router") {
            if (Test-Path -LiteralPath $targetMarker) { Remove-Item -LiteralPath $targetMarker -Force }
            if (Test-Path -LiteralPath $standaloneRoot) { Remove-PathSafe -Path $standaloneRoot }
        }
        Write-Output "Uninstalled gsk-* skills from $targetAbs"
        exit 0
    }

    if (-not (Test-Path $targetAgents)) {
        New-Item -ItemType Directory -Path $targetAgents -Force | Out-Null
    }

    $resolvedAcademyRoot = $RepoRoot
    if ($Standalone) {
        Remove-PathSafe -Path $standaloneRoot
        New-Item -ItemType Directory -Path $standaloneRoot -Force | Out-Null
        foreach ($sub in @("adapters", "scripts", "templates")) {
            $srcSub = Join-Path $RepoRoot $sub
            if (Test-Path $srcSub) {
                Copy-Item -Path $srcSub -Destination (Join-Path $standaloneRoot $sub) -Recurse -Force
            }
        }
        foreach ($f in @("manifest.json", "profiles.json", "FAST_DISPATCH.md", "AGENTS.md", "CLAUDE.md")) {
            $srcFile = Join-Path $RepoRoot $f
            if (Test-Path $srcFile) {
                Copy-Item -Path $srcFile -Destination (Join-Path $standaloneRoot $f) -Force
            }
        }
        $resolvedAcademyRoot = $standaloneRoot
    }

    foreach ($d in $selectedSkills) {
        $dst = Join-Path $targetAgents $d.Name
        Remove-PathSafe -Path $dst
        Copy-Item -Path $d.FullName -Destination $dst -Recurse -Force
        Write-Utf8NoBom -Path (Join-Path $dst ".gsk_root") -Text $resolvedAcademyRoot
    }
    Write-Utf8NoBom -Path $targetMarker -Text $resolvedAcademyRoot

    # Link <game_dir>\.claude\skills -> <game_dir>\.agents\skills (or per-skill if .claude\skills already has other content)
    $claudeStatus = ""
    if (-not (Test-Path -LiteralPath $targetClaude) -or (Test-IsReparsePoint -Path $targetClaude)) {
        $kind = New-DirJunctionOrCopy -LinkPath $targetClaude -TargetPath $targetAgents
        $claudeStatus = "$targetClaude -> $targetAgents ($kind)"
    } else {
        $kind = "junction"
        foreach ($d in $selectedSkills) {
            $kind = New-DirJunctionOrCopy -LinkPath (Join-Path $targetClaude $d.Name) -TargetPath (Join-Path $targetAgents $d.Name)
        }
        $claudeStatus = "per-skill $kind inside existing $targetClaude"
    }

    Write-Output "Installed $($selectedSkills.Count) gsk-* skills (Mode=$effectiveMode, Standalone=$Standalone) to $targetAgents"
    Write-Output "Claude mirror: $claudeStatus"
    Write-Output "Recorded root marker: $targetMarker -> $resolvedAcademyRoot"
    exit 0
}

Write-Output "Usage:"
Write-Output "  .\install.ps1 -List [-Mode router|full] [-Chapter <id>]"
Write-Output "  .\install.ps1 -Global [-Mode router|full] [-Uninstall]"
Write-Output "  .\install.ps1 -Target <game_dir> [-Mode router|full] [-Standalone] [-Uninstall]"
exit 1
