param(
    [Parameter(Mandatory = $true)][string]$BackupDir,
    [string]$DataDir = "$env:LOCALAPPDATA\LocalResearchChat"
)
$ErrorActionPreference = 'Stop'
# Run only after stopping the application. Preserve all existing data for recovery.
$sourceDatabase = Join-Path $BackupDir 'chat.sqlite3'
if (-not (Test-Path -LiteralPath $sourceDatabase -PathType Leaf)) { throw 'Backup database is missing.' }
$null = New-Item -ItemType Directory -Path $DataDir -Force
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$currentDatabase = Join-Path $DataDir 'chat.sqlite3'
if (Test-Path -LiteralPath $currentDatabase) { Rename-Item -LiteralPath $currentDatabase -NewName "chat-before-restore-$stamp.sqlite3" }
$currentKnowledge = Join-Path $DataDir 'knowledge'
$backupKnowledge = Join-Path $BackupDir 'knowledge'
if (Test-Path -LiteralPath $backupKnowledge) {
    if (Test-Path -LiteralPath $currentKnowledge) { Rename-Item -LiteralPath $currentKnowledge -NewName "knowledge-before-restore-$stamp" }
    Copy-Item -LiteralPath $backupKnowledge -Destination $currentKnowledge -Recurse
}
Copy-Item -LiteralPath $sourceDatabase -Destination $currentDatabase
Write-Host 'Restore complete. Recovery copies were preserved. Run the database integrity check before restarting.'
