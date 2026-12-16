<#
.SYNOPSIS
    Movieola AI — Updater unificato per il modulo principale (GitHub) e per le singole skill upstream.
.EXAMPLE
    .\update.ps1 -Check
    .\update.ps1 -Self
    .\update.ps1 -Skills
    .\update.ps1 -Skills -Filter ghost-editor
    .\update.ps1 -All -SyncTarget antigravity
#>
[CmdletBinding()]
param(
    [switch]$Check,
    [switch]$Self,
    [switch]$Skills,
    [switch]$All,
    [string]$Filter = "",
    [ValidateSet("", "antigravity", "claude", "codex", "cursor", "gemini", "opencode", "all")]
    [string]$SyncTarget = "",
    [ValidateSet("core", "all")]
    [string]$Tier = "all",
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$SourcesPath = Join-Path $RepoRoot "skills-sources.json"

if (-not (Test-Path -LiteralPath $SourcesPath)) {
    throw "Manifest non trovato: $SourcesPath"
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "Git non trovato nel PATH."
}

$manifest = Get-Content -LiteralPath $SourcesPath -Raw -Encoding UTF8 | ConvertFrom-Json

# Default: se non e' passato alcun flag, esegue -Check
if (-not $Check -and -not $Self -and -not $Skills -and -not $All) {
    $Check = $true
}
if ($All) {
    $Self = $true
    $Skills = $true
}

function Get-RemoteHeadShort {
    param([string]$RepoUrl, [string]$Branch)
    if (-not $RepoUrl) { return $null }
    $out = & git ls-remote $RepoUrl "refs/heads/$Branch" 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $out) {
        $out = & git ls-remote $RepoUrl HEAD 2>$null
    }
    if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
    $line = ($out | Select-Object -First 1)
    if ($line -match '^([0-9a-f]{7,40})\s+') {
        return $Matches[1].Substring(0, 7)
    }
    return $null
}

function Resolve-SkillSourceDir {
    param([string]$CloneDir, [string]$SourceRel, [string]$SkillName)
    if ($SourceRel -eq "." -or -not $SourceRel) {
        return $CloneDir
    }
    $direct = Join-Path $CloneDir ($SourceRel -replace '/', '\')
    if (Test-Path -LiteralPath (Join-Path $direct "SKILL.md")) {
        return $direct
    }
    $alt = Join-Path $CloneDir $SkillName
    if (Test-Path -LiteralPath (Join-Path $alt "SKILL.md")) {
        return $alt
    }
    $found = Get-ChildItem -LiteralPath $CloneDir -Recurse -Filter "SKILL.md" -ErrorAction SilentlyContinue |
        Where-Object { (Split-Path -Leaf $_.DirectoryName) -eq $SkillName } |
        Select-Object -First 1
    if ($found) {
        return $found.DirectoryName
    }
    return $null
}

function Sync-DirectoryClean {
    param([string]$Src, [string]$Dst, [string[]]$ExcludeDirs)
    New-Item -ItemType Directory -Force -Path $Dst | Out-Null
    $xd = @()
    foreach ($e in $ExcludeDirs) {
        if ($e) { $xd += $e }
    }
    $args = @($Src, $Dst, "/MIR", "/NFL", "/NDL", "/NJH", "/NJS", "/NC", "/NS")
    if ($xd.Count -gt 0) {
        $args += "/XD"
        $args += $xd
    }
    & robocopy @args | Out-Null
    if ($LASTEXITCODE -ge 8) {
        throw "robocopy fallito ($LASTEXITCODE): $Src -> $Dst"
    }
}

function Update-SelfRepo {
    param([bool]$DryRun)
    Write-Host "`n=== Movieola AI (Modulo Principale) ==="
    $isGit = Test-Path -LiteralPath (Join-Path $RepoRoot ".git")
    $remoteName = if ($manifest.self.remote) { $manifest.self.remote } else { "origin" }
    $branch = if ($manifest.self.branch) { $manifest.self.branch } else { "main" }
    $repoUrl = $manifest.self.repo

    if (-not $isGit) {
        Write-Host "[INFO] Questa cartella non e' ancora un repository Git."
        if ($repoUrl) {
            Write-Host "       Esegui 'git init && git remote add $remoteName $repoUrl' per collegarla a GitHub."
        } else {
            Write-Host "       Quando crei la repo GitHub, imposta 'self.repo' in skills-sources.json ed esegui 'git init && git remote add origin <URL>'."
        }
        return
    }

    if (-not $repoUrl) {
        $repoUrl = (& git -C $RepoRoot remote get-url $remoteName 2>$null)
    }
    if (-not $repoUrl) {
        Write-Host "[WARN] Nessun remote '$remoteName' configurato e 'self.repo' vuoto in skills-sources.json."
        return
    }

    $localSha = (& git -C $RepoRoot rev-parse --short HEAD 2>$null)
    $remoteSha = Get-RemoteHeadShort -RepoUrl $repoUrl -Branch $branch
    if (-not $remoteSha) {
        Write-Host "[WARN] Impossibile raggiungere il remote $repoUrl ($branch)."
        return
    }
    if ($localSha -eq $remoteSha) {
        Write-Host "[OK]   Movieola AI gia' aggiornato ($localSha)."
        return
    }
    Write-Host "[UPD]  Movieola AI: $localSha -> $remoteSha ($repoUrl)"
    if ($DryRun) { return }

    $dirty = & git -C $RepoRoot status --porcelain
    if ($dirty -and -not $Force) {
        Write-Host "[SKIP] Modifiche locali non committate: fai commit/stash oppure rilancia con -Force."
        return
    }
    & git -C $RepoRoot fetch $remoteName $branch
    & git -C $RepoRoot pull --ff-only $remoteName $branch
    if ($LASTEXITCODE -ne 0) {
        throw "git pull --ff-only fallito. Risolvi manualmente eventuali divergenze."
    }
    Write-Host "[OK]   Movieola AI aggiornato a $remoteSha."
}

function Update-UpstreamSkills {
    param([bool]$DryRun)
    Write-Host "`n=== Skill Upstream (skills-sources.json) ==="
    $modified = $false
    $defaultEx = @($manifest.defaultExclude)
    $today = (Get-Date).ToString("yyyy-MM-dd")

    foreach ($up in $manifest.upstreams) {
        $matchedSkills = @()
        if (-not $Filter) {
            $matchedSkills = @($up.skills)
        } elseif ($up.id -like "*$Filter*") {
            $matchedSkills = @($up.skills)
        } else {
            $matchedSkills = @($up.skills | Where-Object { $_.name -like "*$Filter*" })
        }
        if ($matchedSkills.Count -eq 0) { continue }

        $remoteSha = Get-RemoteHeadShort -RepoUrl $up.repo -Branch $up.branch
        if (-not $remoteSha) {
            Write-Host "[WARN] $($up.id): impossibile contattare $($up.repo)"
            continue
        }

        $localSha = if ($up.lastCommit) { $up.lastCommit } else { "(non tracciato)" }
        if ($up.lastCommit -eq $remoteSha -and -not $Force) {
            Write-Host "[OK]   $($up.id) ($($matchedSkills.Count) skill) gia' aggiornato ($remoteSha)"
            continue
        }

        Write-Host "[UPD]  $($up.id) ($($matchedSkills.Count) skill): $localSha -> $remoteSha"
        if ($DryRun) { continue }

        $tmpDir = Join-Path ([System.IO.Path]::GetTempPath()) ("movieola-upd-" + $up.id + "-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
        try {
            & git clone --depth 1 --branch $up.branch $up.repo $tmpDir 2>$null
            if ($LASTEXITCODE -ne 0) {
                & git clone --depth 1 $up.repo $tmpDir
            }
            if ($LASTEXITCODE -ne 0) {
                throw "Clone fallito per $($up.repo)"
            }

            $excl = if ($up.exclude) { @($up.exclude) } else { $defaultEx }
            foreach ($sk in $matchedSkills) {
                $srcDir = Resolve-SkillSourceDir -CloneDir $tmpDir -SourceRel $sk.source -SkillName $sk.name
                if (-not $srcDir) {
                    Write-Host "  [WARN] $($sk.name): sorgente '$($sk.source)' non trovata in $($up.id), saltata."
                    continue
                }
                $dstDir = Join-Path $RepoRoot ($sk.target -replace '/', '\')
                Sync-DirectoryClean -Src $srcDir -Dst $dstDir -ExcludeDirs $excl
                Write-Host "  [SYNC] $($sk.name) -> $($sk.target)"
            }

            $up.lastCommit = $remoteSha
            $up.updatedAt = $today
            $modified = $true
        } finally {
            if (Test-Path -LiteralPath $tmpDir) {
                Remove-Item -LiteralPath $tmpDir -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
    }

    if ($modified -and -not $DryRun) {
        $json = $manifest | ConvertTo-Json -Depth 6
        Set-Content -LiteralPath $SourcesPath -Value $json -Encoding UTF8
        Write-Host "`n[OK] Aggiornato lockfile skills-sources.json."
    }
}

if ($Check) {
    Update-SelfRepo -DryRun $true
    Update-UpstreamSkills -DryRun $true
} else {
    if ($Self) { Update-SelfRepo -DryRun $false }
    if ($Skills) { Update-UpstreamSkills -DryRun $false }
    if ($SyncTarget) {
        Write-Host "`n=== Re-sync harness ($SyncTarget) ==="
        & (Join-Path $RepoRoot "install.ps1") -Target $SyncTarget -Tier $Tier
    }
}
