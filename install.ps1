<#
.SYNOPSIS
    Movieola AI — Installer universale multi-harness per Windows (PowerShell 5.1+).
.EXAMPLE
    .\install.ps1 -Target antigravity -Tier all
    .\install.ps1 -Target all -Tier core
    .\install.ps1 -Target project -ProjectDir "C:\...\Editing AI" -Brand studio-palmisano
#>
[CmdletBinding()]
param(
    [ValidateSet("antigravity", "claude", "codex", "cursor", "gemini", "opencode", "project", "all")]
    [string]$Target = "antigravity",

    [ValidateSet("core", "all")]
    [string]$Tier = "all",

    [ValidateSet("link", "copy")]
    [string]$Mode = "link",

    [string]$ProjectDir = "",

    [string]$Brand = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$HomeDir = $env:USERPROFILE

function Set-DirEntry {
    param([string]$Source, [string]$Dest, [string]$EntryMode = $Mode)
    if (Test-Path -LiteralPath $Dest) {
        $item = Get-Item -LiteralPath $Dest -Force
        if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) {
            [System.IO.Directory]::Delete($Dest)
        } else {
            Remove-Item -LiteralPath $Dest -Recurse -Force
        }
    }
    $parent = Split-Path -Parent $Dest
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Force -Path $parent | Out-Null
    }
    if ($EntryMode -eq "link") {
        cmd /c mklink /J "`"$Dest`"" "`"$Source`"" | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "Impossibile creare junction: $Dest -> $Source"
        }
    } else {
        Copy-Item -LiteralPath $Source -Destination $Dest -Recurse -Force
    }
}

function Get-TierSkills {
    param([string]$SelectedTier)
    $list = @()
    $tiers = if ($SelectedTier -eq "all") { @("core", "extra") } else { @("core") }
    foreach ($t in $tiers) {
        $dir = Join-Path $RepoRoot "skills\$t"
        if (Test-Path -LiteralPath $dir) {
            Get-ChildItem -LiteralPath $dir -Directory | ForEach-Object {
                $list += [PSCustomObject]@{
                    Name = $_.Name
                    Tier = $t
                    Path = $_.FullName
                }
            }
        }
    }
    return $list
}

function Install-SkillsFlat {
    param([string]$DestSkillsDir, [string]$SelectedTier, [string]$EntryMode = $Mode)
    New-Item -ItemType Directory -Force -Path $DestSkillsDir | Out-Null
    $skills = Get-TierSkills -SelectedTier $SelectedTier
    foreach ($s in $skills) {
        Set-DirEntry -Source $s.Path -Dest (Join-Path $DestSkillsDir $s.Name) -EntryMode $EntryMode
    }
    Write-Host "[OK] Installate $($skills.Count) skill ($SelectedTier) in $DestSkillsDir ($EntryMode)"
}

function Install-Antigravity {
    $pluginsRoot = Join-Path $HomeDir ".gemini\config\plugins"
    $corePlugin = Join-Path $pluginsRoot "movieola-ai"
    New-Item -ItemType Directory -Force -Path (Join-Path $corePlugin "skills"), (Join-Path $corePlugin "rules"), (Join-Path $corePlugin "agents"), (Join-Path $corePlugin "assets") | Out-Null

    $logoSrc = Join-Path $RepoRoot "assets\logo.png"
    $hasLogo = Test-Path -LiteralPath $logoSrc
    if ($hasLogo) {
        Copy-Item -LiteralPath $logoSrc -Destination (Join-Path $corePlugin "assets\logo.png") -Force
    }

    $coreObj = [ordered]@{
        name = "movieola-ai"
        displayName = "Movieola AI"
        version = "1.0.0"
        description = "Core AI video editing suite: Movieola workflow orchestrator, Ghost Editor, HyperFrames, FFmpeg, motion doctrine, captions, and automated QA."
        author = @{ name = "Drago Labs"; url = "https://github.com/dragolab" }
        homepage = "https://github.com/dragolab/Movieola-AI"
        repository = "https://github.com/dragolab/Movieola-AI"
        suggestedPrompts = @(
            "Prepara e monta un nuovo reel seguendo le linee guida del brand",
            "Esegui il controllo QA su reel.json e verifica i contact sheet",
            "Crea un nuovo profilo brand partendo dal template Movieola AI"
        )
    }
    if ($hasLogo) { $coreObj["logo"] = "assets/logo.png" }
    $coreManifest = $coreObj | ConvertTo-Json -Depth 4
    Set-Content -LiteralPath (Join-Path $corePlugin "plugin.json") -Value $coreManifest -Encoding UTF8

    $rulesContent = (Get-Content -LiteralPath (Join-Path $RepoRoot "rules\AGENTS.md") -Raw -Encoding UTF8) +
        "`n`n## Percorso Repository Movieola AI`n- Root: ``$RepoRoot```n- Linee guida generali: ``$RepoRoot\guidelines\GENERAL.md```n- Profili brand: ``$RepoRoot\brands\```n- Script pipeline: ``$RepoRoot\scripts\```n"
    Set-Content -LiteralPath (Join-Path $corePlugin "rules\AGENTS.md") -Value $rulesContent -Encoding UTF8
    Copy-Item -LiteralPath (Join-Path $RepoRoot "agents\reel-qa.md") -Destination (Join-Path $corePlugin "agents\reel-qa.md") -Force

    # Antigravity plugin scanner su Windows non attraversa le directory junction: usa sempre copia reale
    Install-SkillsFlat -DestSkillsDir (Join-Path $corePlugin "skills") -SelectedTier "core" -EntryMode "copy"
    Write-Host "[OK] Plugin Antigravity (Core) pronto in $corePlugin"

    if ($Tier -eq "all") {
        $extraPlugin = Join-Path $pluginsRoot "movieola-ai-extra"
        New-Item -ItemType Directory -Force -Path (Join-Path $extraPlugin "skills"), (Join-Path $extraPlugin "assets") | Out-Null
        if ($hasLogo) {
            Copy-Item -LiteralPath $logoSrc -Destination (Join-Path $extraPlugin "assets\logo.png") -Force
        }

        $extraObj = [ordered]@{
            name = "movieola-ai-extra"
            displayName = "Movieola AI — Extra Formats"
            version = "1.0.0"
            description = "Optional Movieola AI skills for special video formats and imports: audiograms, lower thirds, YouTube intro/outro, slideshows, Figma, style sampling, reverse video, and HyperFrames registry."
            author = @{ name = "Drago Labs"; url = "https://github.com/dragolab" }
        homepage = "https://github.com/dragolab/Movieola-AI"
        repository = "https://github.com/dragolab/Movieola-AI"
            suggestedPrompts = @(
                "Crea un audiogramma verticale con waveform e sottotitoli sincronizzati",
                "Realizza un lower-third coordinato al brand per lo speaker",
                "Ricostruisci questo video di riferimento come progetto HyperFrames"
            )
        }
        if ($hasLogo) { $extraObj["logo"] = "assets/logo.png" }
        $extraManifest = $extraObj | ConvertTo-Json -Depth 4
        Set-Content -LiteralPath (Join-Path $extraPlugin "plugin.json") -Value $extraManifest -Encoding UTF8

        $extraDir = Join-Path $RepoRoot "skills\extra"
        $count = 0
        Get-ChildItem -LiteralPath $extraDir -Directory | ForEach-Object {
            Set-DirEntry -Source $_.FullName -Dest (Join-Path $extraPlugin "skills\$($_.Name)") -EntryMode "copy"
            $count++
        }
        Write-Host "[OK] Plugin Antigravity (Extra, $count skill) pronto in $extraPlugin"
    }
}

function Install-Claude {
    Install-SkillsFlat -DestSkillsDir (Join-Path $HomeDir ".claude\skills") -SelectedTier $Tier
    $agentsDir = Join-Path $HomeDir ".claude\agents"
    New-Item -ItemType Directory -Force -Path $agentsDir | Out-Null
    Copy-Item -LiteralPath (Join-Path $RepoRoot "agents\reel-qa.md") -Destination (Join-Path $agentsDir "reel-qa.md") -Force
    Write-Host "[OK] Agente reel-qa installato in $agentsDir"
}

function Install-Codex {
    Install-SkillsFlat -DestSkillsDir (Join-Path $HomeDir ".codex\skills") -SelectedTier $Tier
}

function Install-Cursor {
    Install-SkillsFlat -DestSkillsDir (Join-Path $HomeDir ".cursor\skills") -SelectedTier $Tier
}

function Install-Gemini {
    Install-SkillsFlat -DestSkillsDir (Join-Path $HomeDir ".gemini\skills") -SelectedTier $Tier
}

function Install-OpenCode {
    Install-SkillsFlat -DestSkillsDir (Join-Path $HomeDir ".config\opencode\skills") -SelectedTier $Tier
}

function Install-Project {
    if (-not $ProjectDir) {
        throw "Specifica -ProjectDir quando usi -Target project."
    }
    New-Item -ItemType Directory -Force -Path $ProjectDir | Out-Null
    $agentsDir = Join-Path $ProjectDir ".agents"
    New-Item -ItemType Directory -Force -Path $agentsDir | Out-Null

    $corePosix = (Join-Path $RepoRoot "skills\core") -replace "\\", "/"
    $extraPosix = (Join-Path $RepoRoot "skills\extra") -replace "\\", "/"
    $entries = @(@{ path = $corePosix })
    if ($Tier -eq "all") {
        $entries += @{ path = $extraPosix }
    }
    $skillsJson = @{ entries = $entries } | ConvertTo-Json -Depth 4
    Set-Content -LiteralPath (Join-Path $agentsDir "skills.json") -Value $skillsJson -Encoding UTF8
    Write-Host "[OK] Configurato $agentsDir\skills.json ($Tier)"

    if ($Brand) {
        $brandSrc = Join-Path $RepoRoot "brands\$Brand\brand.json"
        if (-not (Test-Path -LiteralPath $brandSrc)) {
            throw "Brand '$Brand' non trovato in $RepoRoot\brands\"
        }
        Copy-Item -LiteralPath $brandSrc -Destination (Join-Path $ProjectDir "brand.json") -Force
        Write-Host "[OK] Copiato brand.json ('$Brand') in $ProjectDir"
    }
}

$targets = if ($Target -eq "all") { @("antigravity", "claude", "codex", "cursor", "gemini", "opencode") } else { @($Target) }

foreach ($t in $targets) {
    switch ($t) {
        "antigravity" { Install-Antigravity }
        "claude"      { Install-Claude }
        "codex"       { Install-Codex }
        "cursor"      { Install-Cursor }
        "gemini"      { Install-Gemini }
        "opencode"    { Install-OpenCode }
        "project"     { Install-Project }
    }
}
