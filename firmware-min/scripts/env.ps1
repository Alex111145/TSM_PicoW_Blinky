$env:PATH = "C:\Program Files\CMake\bin;C:\Program Files (x86)\Arm GNU Toolchain arm-none-eabi\14.2 rel1\bin;C:\Program Files\SEGGER\JLink_V980;" + $env:PATH
$env:PICO_TOOLCHAIN_PATH = "C:\Program Files (x86)\Arm GNU Toolchain arm-none-eabi\14.2 rel1"
$env:PICO_SDK_PATH = (Resolve-Path "$PSScriptRoot\..\..\pico-sdk").Path
$FirmwareDir = (Resolve-Path "$PSScriptRoot\..").Path
$JLinkExe = "C:\Program Files\SEGGER\JLink_V980\JLink.exe"
