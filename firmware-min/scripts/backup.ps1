. "$PSScriptRoot\env.ps1"
Set-Location $FirmwareDir
New-Item -ItemType Directory -Force ..\backup | Out-Null
& $JLinkExe -NoGui 1 -ExitOnError 1 -CommandFile scripts\backup.jlink
Get-Item ..\backup\picow_flash_backup.bin -ErrorAction SilentlyContinue
