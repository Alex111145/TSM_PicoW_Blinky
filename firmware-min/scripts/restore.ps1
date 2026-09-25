. "$PSScriptRoot\env.ps1"
Set-Location $FirmwareDir
if (-not (Test-Path ..\backup\picow_flash_backup.bin)) { Write-Error "Nessun backup trovato"; exit 1 }
& $JLinkExe -NoGui 1 -ExitOnError 1 -CommandFile scripts\restore.jlink
exit $LASTEXITCODE
