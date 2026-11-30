#!/usr/bin/env bash
# Runs the on-target Unity tests (CTest + SEGGER J-Run/RTT on the Pico W) inside the
# devcontainer Docker image and stores log and JUnit report in test-results/<date>-docker/.
#
# Prerequisites on the host (the PC the Pico W + J-Link are plugged into):
#   - Docker running
#   - JLinkRemoteServerCL (Windows) / JLinkRemoteServerCLExe (Linux) running, no arguments needed
# Usage (from anywhere):
#   firmware/scripts/run-target-tests-docker.sh
#   PICO_SEGGER_IP=host.docker.internal firmware/scripts/run-target-tests-docker.sh
#   CTEST_ARGS="-R Sensor" firmware/scripts/run-target-tests-docker.sh   # run one group only
set -euo pipefail

FIRMWARE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE_TAG="tsm-picow-sensor-dev"
BUILD_VOLUME="tsm-picow-sensor-build" # keeps the container build apart from a host build/ folder
RESULT_DIR="test-results/$(date +%Y-%m-%d)-docker"
CTEST_ARGS="${CTEST_ARGS:-}"

if ! command -v docker >/dev/null 2>&1; then
  echo "docker not found in PATH" >&2
  exit 2
fi

echo "== Building image ${IMAGE_TAG} from .devcontainer/Dockerfile"
docker build -t "${IMAGE_TAG}" -f "${FIRMWARE_DIR}/.devcontainer/Dockerfile" "${FIRMWARE_DIR}/.devcontainer"

mkdir -p "${FIRMWARE_DIR}/${RESULT_DIR}"

# PICO_SEGGER_IP comes from .devcontainer/devcontainer.env; a variable set in the shell wins.
ENV_OVERRIDE=()
if [ -n "${PICO_SEGGER_IP:-}" ]; then
  ENV_OVERRIDE=(-e "PICO_SEGGER_IP=${PICO_SEGGER_IP}")
fi

# the container reaches the J-Link Remote Server on the host through host.docker.internal
# (built in with Docker Desktop, host-gateway entry needed with Docker Engine on Linux)
echo "== Running the on-target tests (result folder: ${RESULT_DIR})"
set +e
# the image entrypoint is bash, so the last argument is the script to run in the container
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  --env-file "${FIRMWARE_DIR}/.devcontainer/devcontainer.env" \
  ${ENV_OVERRIDE[@]+"${ENV_OVERRIDE[@]}"} \
  -e "RESULT_DIR=${RESULT_DIR}" \
  -e "CTEST_ARGS=${CTEST_ARGS}" \
  -e "HOST_UID=$(id -u)" -e "HOST_GID=$(id -g)" \
  -v "${FIRMWARE_DIR}:/workspace" \
  -v "${BUILD_VOLUME}:/workspace/build" \
  -w /workspace \
  "${IMAGE_TAG}" scripts/run-target-tests-inside.sh
status=$?
set -e

echo "== Exit code ${status}; log and JUnit report in ${FIRMWARE_DIR}/${RESULT_DIR}"
exit "${status}"
