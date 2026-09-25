. "$PSScriptRoot\..\firmware\scripts\env.ps1"
$root = (Resolve-Path "$PSScriptRoot\..").Path
$proj = "$root\course\TSM_PicoW_Sensor"
$env:picotool_DIR = "$root\tools\picotool\picotool"
$env:pioasm_DIR = "$root\tools\sdk-tools\pioasm"

if (-not (Test-Path "$proj\build\Release\build.ninja")) {
  cmake -S $proj --preset Release
  if ($LASTEXITCODE -ne 0) { exit 1 }
}
cmake --build "$proj\build\Release"
if ($LASTEXITCODE -ne 0) { exit 1 }

$elf = "$proj\build\Release\TSM_PicoW_Sensor.elf"
$bin = "$proj\build\Release\TSM_PicoW_Sensor.bin"
$script = "$env:TEMP\flash_course_release.jlink"
@"
r
loadfile $elf
verifybin $bin 0x10000000
r
g
qc
"@ | Set-Content -Encoding ascii $script
& $JLinkExe -device RP2040_M0_0 -if SWD -speed 4000 -autoconnect 1 -NoGui 1 -ExitOnError 1 -CommandFile $script
$rc = $LASTEXITCODE
Remove-Item $script -ErrorAction SilentlyContinue
exit $rc
