# Runs the on-target Unity tests (CTest + SEGGER J-Run/RTT on the Pico W) inside the
# devcontainer Docker image and stores log and JUnit report in test-results\<date>-docker\.
#
# Prerequisites on this PC (the one the Pico W + J-Link are plugged into):
#   - Docker Desktop running
#   - JLinkRemoteServerCL.exe running (no arguments needed)
# Usage (PowerShell):
#   .\firmware\scripts\run-target-tests-docker.ps1
#   .\firmware\scripts\run-target-tests-docker.ps1 -SeggerIp host.docker.internal
#   .\firmware\scripts\run-target-tests-docker.ps1 -CtestArgs '-R Sensor'   # one group only
param(
  [string]$SeggerIp = $env:PICO_SEGGER_IP, # default: value of .devcontainer\devcontainer.env
  [string]$CtestArgs = ''
)
$ErrorActionPreference = 'Stop'

$FirmwareDir = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ImageTag = 'tsm-picow-sensor-dev'
$BuildVolume = 'tsm-picow-sensor-build' # keeps the container build apart from a host build\ folder
$ResultDir = 'test-results/{0}-docker' -f (Get-Date -Format 'yyyy-MM-dd')

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  Write-Error 'docker not found in PATH'
  exit 2
}

Write-Host "== Building image $ImageTag from .devcontainer/Dockerfile"
docker build -t $ImageTag -f (Join-Path $FirmwareDir '.devcontainer/Dockerfile') (Join-Path $FirmwareDir '.devcontainer')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

New-Item -ItemType Directory -Force -Path (Join-Path $FirmwareDir $ResultDir) | Out-Null

$RunArgs = @(
  'run', '--rm',
  '--add-host=host.docker.internal:host-gateway',
  '--env-file', (Join-Path $FirmwareDir '.devcontainer/devcontainer.env')
)
if ($SeggerIp) { $RunArgs += @('-e', "PICO_SEGGER_IP=$SeggerIp") } # overrides the env file
$RunArgs += @(
  '-e', "RESULT_DIR=$ResultDir",
  '-e', "CTEST_ARGS=$CtestArgs",
  '-v', "${FirmwareDir}:/workspace",
  '-v', "${BuildVolume}:/workspace/build",
  '-w', '/workspace',
  $ImageTag,
  'scripts/run-target-tests-inside.sh' # the image entrypoint is bash
)

# the container reaches the J-Link Remote Server on this PC through host.docker.internal
Write-Host "== Running the on-target tests (result folder: $ResultDir)"
docker @RunArgs
$status = $LASTEXITCODE

Write-Host "== Exit code $status; log and JUnit report in $(Join-Path $FirmwareDir $ResultDir)"
exit $status
