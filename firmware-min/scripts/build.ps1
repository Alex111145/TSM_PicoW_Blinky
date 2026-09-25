param([switch]$Clean)
. "$PSScriptRoot\env.ps1"
Set-Location $FirmwareDir
if ($Clean -and (Test-Path build)) { Remove-Item -Recurse -Force build }
if (-not (Test-Path build\build.ninja)) {
  cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Debug
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
cmake --build build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
arm-none-eabi-size build\tsm_picow.elf
