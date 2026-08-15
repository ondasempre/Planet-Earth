<#
.SYNOPSIS
    Verifica se Muse Glimmer e' installato e funzionante su questa macchina Windows.

.DESCRIPTION
    Equivalente PowerShell di scripts/check_muse_glimmer.sh, per chi non usa
    WSL o Git Bash. Controlla entrambi i percorsi di installazione (tag in
    Ollama e pesi sul disco), prova una generazione reale e stampa un
    verdetto. Non scarica nulla.

    Compatibile con Windows PowerShell 5.1 (quello incluso in Windows) e con
    PowerShell 7+.

.PARAMETER NoGenerate
    Salta la prova di inferenza: verifica solo la presenza del modello.

.EXAMPLE
    .\scripts\check_muse_glimmer.ps1

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\check_muse_glimmer.ps1
#>

[CmdletBinding()]
param(
    [switch]$NoGenerate
)

$ErrorActionPreference = 'Continue'

$OllamaHost = $env:OLLAMA_HOST
if ([string]::IsNullOrWhiteSpace($OllamaHost)) { $OllamaHost = 'http://localhost:11434' }
$OllamaHost = $OllamaHost.TrimEnd('/')

$ModelsDir = $env:MUSE_GLIMMER_DIR
if ([string]::IsNullOrWhiteSpace($ModelsDir)) { $ModelsDir = 'models\muse-glimmer' }

$HfCache = $env:HF_HOME
if ([string]::IsNullOrWhiteSpace($HfCache)) { $HfCache = Join-Path $env:USERPROFILE '.cache\huggingface' }
$HfCache = Join-Path $HfCache 'hub'

function Write-Ok   { param($m) Write-Host "[ok]   $m" -ForegroundColor Green }
function Write-No   { param($m) Write-Host "[no]   $m" -ForegroundColor Red }
function Write-Info { param($m) Write-Host "[..]   $m" -ForegroundColor Cyan }

$foundTag = $null
$foundWeights = $false

Write-Host "Verifica Muse Glimmer su $env:COMPUTERNAME"
Write-Host ""

# --- Memoria ----------------------------------------------------------------

try {
    $ramBytes = (Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop).TotalPhysicalMemory
    $ramGb = [math]::Round($ramBytes / 1GB)
    Write-Info "Memoria di sistema: $ramGb GB (consigliati: 24 GB quantizzato, 64 GB BF16)"
} catch {
    Write-Info "Memoria di sistema: non rilevata"
}

# --- Percorso 1: Ollama -----------------------------------------------------

Write-Host ""
Write-Host "-- Ollama --"

$ollamaCmd = Get-Command ollama -ErrorAction SilentlyContinue
$serverUp = $false

if (-not $ollamaCmd) {
    Write-No "Ollama non installato (nessun comando 'ollama' nel PATH)"
} else {
    Write-Ok "Ollama installato: $($ollamaCmd.Source)"
    try {
        $tags = Invoke-RestMethod -Uri "$OllamaHost/api/tags" -TimeoutSec 5 -ErrorAction Stop
        $serverUp = $true
        Write-Ok "Server Ollama attivo su $OllamaHost"
    } catch {
        Write-No "Server Ollama non raggiungibile su $OllamaHost"
        Write-Info "Avvialo con 'ollama serve', oppure apri l'app Ollama"
    }
}

if ($serverUp) {
    $names = @($tags.models | ForEach-Object { $_.name })
    $match = @($names | Where-Object { $_ -like 'muse-glimmer*' })
    if ($match.Count -gt 0) {
        $foundTag = $match[0]
        Write-Ok "Muse Glimmer presente in Ollama: $foundTag"
        $tags.models |
            Where-Object { $_.name -like 'muse-glimmer*' } |
            ForEach-Object {
                $sizeGb = [math]::Round($_.size / 1GB, 1)
                Write-Host "       $($_.name)  —  $sizeGb GB"
            }
    } else {
        Write-No "Nessun modello 'muse-glimmer' fra quelli scaricati in Ollama"
        if ($names.Count -gt 0) { Write-Info "Modelli presenti: $($names -join ', ')" }
    }
}

# --- Percorso 2: pesi sul disco ---------------------------------------------

Write-Host ""
Write-Host "-- Pesi sul disco --"

if (Test-Path $HfCache) {
    $hfDirs = @(Get-ChildItem -Path $HfCache -Directory -Filter '*Muse-Glimmer*' -ErrorAction SilentlyContinue)
    if ($hfDirs.Count -gt 0) {
        foreach ($d in $hfDirs) {
            $bytes = (Get-ChildItem -Path $d.FullName -Recurse -File -ErrorAction SilentlyContinue |
                      Measure-Object -Property Length -Sum).Sum
            $gb = [math]::Round($bytes / 1GB, 1)
            Write-Ok "Cache Hugging Face: $($d.Name) ($gb GB)"
            $foundWeights = $true
        }
    } else {
        Write-No "Nessun repo Muse-Glimmer nella cache Hugging Face ($HfCache)"
    }
} else {
    Write-No "Cache Hugging Face inesistente ($HfCache)"
}

if (Test-Path $ModelsDir) {
    $ggufs = @(Get-ChildItem -Path $ModelsDir -Recurse -Filter '*.gguf' -ErrorAction SilentlyContinue)
    if ($ggufs.Count -gt 0) {
        foreach ($f in $ggufs) {
            $gb = [math]::Round($f.Length / 1GB, 1)
            Write-Ok "GGUF locale: $($f.FullName) ($gb GB)"
            $foundWeights = $true
        }
    } else {
        Write-No "Nessun file .gguf in $ModelsDir"
    }
} else {
    Write-No "Cartella $ModelsDir inesistente"
}

# --- Prova funzionale -------------------------------------------------------

Write-Host ""
Write-Host "-- Prova di generazione --"

if ($NoGenerate) {
    Write-Info "Saltata (-NoGenerate)"
} elseif (-not $foundTag) {
    Write-Info "Saltata: nessun modello servito da Ollama da interrogare"
} else {
    Write-Info "Interrogo $foundTag (il primo caricamento in memoria puo' richiedere minuti)..."
    $body = @{
        model   = $foundTag
        prompt  = 'Rispondi con una sola parola: ciao'
        stream  = $false
        options = @{ num_predict = 16 }
    } | ConvertTo-Json
    try {
        $result = Invoke-RestMethod -Uri "$OllamaHost/api/generate" -Method Post `
            -ContentType 'application/json' -Body $body -TimeoutSec 600 -ErrorAction Stop
        Write-Ok "Il modello risponde:"
        Write-Host "       $($result.response)"
    } catch {
        Write-No "Il modello non ha risposto: $($_.Exception.Message)"
    }
}

# --- Verdetto ---------------------------------------------------------------

Write-Host ""
Write-Host "-- Verdetto --"

if ($foundTag) {
    Write-Host "Muse Glimmer e' installato e servito da Ollama. Per usarlo:"
    Write-Host "    `$env:AI_ENGINE = 'muse-glimmer'"
    Write-Host "    `$env:MUSE_GLIMMER_MODEL = '$foundTag'"
    Write-Host "    python -m local_ai.cli"
} elseif ($foundWeights) {
    Write-Host "I pesi sono sul disco ma nessun server li sta servendo."
    Write-Host "Con llama.cpp:  llama-server -m <file>.gguf -c 8192 --port 8080"
    Write-Host "poi:            `$env:AI_ENGINE = 'remote'; `$env:AI_REMOTE_ENDPOINT = 'http://localhost:8080'"
    Write-Host "Nota: i pesi BF16 (meta-models/Muse-Glimmer-30B) richiedono ~60 GB di memoria;"
    Write-Host "sotto i 64 GB usa il repo -GGUF quantizzato."
} else {
    Write-Host "Muse Glimmer NON risulta installato su questa macchina."
    Write-Host "Per installarlo:  ollama pull muse-glimmer:30b"
}
