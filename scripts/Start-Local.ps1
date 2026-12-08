param([string]$DataDir = "$env:LOCALAPPDATA\LocalResearchChat")
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$env:LOCAL_LLM_DATA = $DataDir
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
$env:OLLAMA_FLASH_ATTENTION = '1'
# KV cache quantization can reduce memory; enable only after a quality comparison.
# $env:OLLAMA_KV_CACHE_TYPE = 'q8_0'
$ollamaCommand = Get-Command ollama -ErrorAction SilentlyContinue
$ollamaExe = if ($ollamaCommand) { $ollamaCommand.Source } else { "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" }
if (-not (Test-Path -LiteralPath $ollamaExe)) { throw 'Ollama is missing. Follow README.md installation steps.' }
$existing = Get-Process -Name 'ollama','ollama app' -ErrorAction SilentlyContinue
if ($existing) {
    throw 'Quit the Ollama tray application and stop any separate ollama serve process first. This script must launch a fresh server to ensure OLLAMA_NO_CLOUD=1 takes effect.'
}
$backend = Start-Process -FilePath $ollamaExe -ArgumentList 'serve' -PassThru -WindowStyle Hidden
try {
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        if ($backend.HasExited) { throw 'Ollama exited. Check for port conflicts and verify installation.' }
        try { $null = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 1; $ready = $true; break } catch { Start-Sleep -Seconds 1 }
    }
    if (-not $ready) { throw 'Ollama did not become ready within 30 seconds.' }
    Write-Host 'Open http://127.0.0.1:8765 after the Python server starts.'
    python app.py
    if ($LASTEXITCODE -ne 0) { throw "Python exited with code $LASTEXITCODE" }
} finally {
    if (-not $backend.HasExited) { Stop-Process -Id $backend.Id }
}
