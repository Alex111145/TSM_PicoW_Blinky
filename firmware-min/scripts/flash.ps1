. "$PSScriptRoot\env.ps1"
Set-Location $FirmwareDir
if (-not (Test-Path build\tsm_picow.elf)) { Write-Error "manca build\tsm_picow.elf: eseguire prima scripts\build.ps1"; exit 1 }
if (-not (Test-Path ..\backup\picow_flash_backup.bin)) {
  Write-Host "Nessun backup: salvo prima i 2 MB di flash attuali..."
  & "$PSScriptRoot\backup.ps1"
  if (-not (Test-Path ..\backup\picow_flash_backup.bin)) { Write-Error "Backup fallito, flash annullato"; exit 1 }
}
& $JLinkExe -NoGui 1 -ExitOnError 1 -CommandFile scripts\flash.jlink
exit $LASTEXITCODE
