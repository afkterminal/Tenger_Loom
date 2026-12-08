param([string]$DataDir = "$env:LOCALAPPDATA\LocalResearchChat", [string]$Destination = "$env:LOCALAPPDATA\LocalResearchChatBackups")
$ErrorActionPreference = 'Stop'
# Stop the application first. Backups contain private plaintext; keep them off cloud sync.
if (-not (Test-Path -LiteralPath "$DataDir\chat.sqlite3")) { throw 'No database at this path.' }
$backupDir = Join-Path $Destination (Get-Date -Format 'yyyyMMdd-HHmmss')
$null = New-Item -ItemType Directory -Path $backupDir -Force
Copy-Item -LiteralPath "$DataDir\chat.sqlite3" -Destination $backupDir
if (Test-Path -LiteralPath "$DataDir\knowledge") { Copy-Item -LiteralPath "$DataDir\knowledge" -Destination $backupDir -Recurse }
Write-Host "Backup: $backupDir"
