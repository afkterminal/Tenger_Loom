param([string]$Model = '')
$ErrorActionPreference = 'Stop'
if (-not $Model) {
    $configPath = Join-Path (Split-Path -Parent $PSScriptRoot) 'config.json'
    $Model = (Get-Content -Raw -LiteralPath $configPath | ConvertFrom-Json).model
}
if ($Model -notmatch '^[a-zA-Z0-9][a-zA-Z0-9_.-]*(/[a-zA-Z0-9][a-zA-Z0-9_.-]*)*(:[a-zA-Z0-9][a-zA-Z0-9_.-]*)?$' -or $Model -match 'cloud') { throw 'Use a local model tag, optionally including its publisher namespace.' }
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD = '1'
$ollamaCommand = Get-Command ollama -ErrorAction SilentlyContinue
$ollamaExe = if ($ollamaCommand) { $ollamaCommand.Source } else { "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" }
if (-not (Test-Path -LiteralPath $ollamaExe)) { throw 'Install Ollama first.' }
& $ollamaExe pull $Model
if ($LASTEXITCODE -ne 0) { throw 'Model pull failed. Start scripts/Start-Local.ps1 in another terminal first.' }
& $ollamaExe show $Model
if ($LASTEXITCODE -ne 0) { throw 'Could not inspect model.' }
