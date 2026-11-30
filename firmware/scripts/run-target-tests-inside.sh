#!/usr/bin/env bash
# Runs inside the devcontainer image (started by run-target-tests-docker.sh/.ps1):
# builds the Test preset and runs the on-target CTest groups with J-Run.
# Expects RESULT_DIR (relative to /workspace), optional CTEST_ARGS, HOST_UID, HOST_GID.

export PATH="$PATH:/opt/SEGGER/JLink"
if ! command -v JRun >/dev/null 2>&1; then
  echo "JRun not found in the image (expected in /opt/SEGGER/JLink)" >&2
  exit 3
fi
echo "PICO_SEGGER_IP=${PICO_SEGGER_IP}"
mkdir -p "${RESULT_DIR}"
{ cmake --preset Test \
    && cmake --build --preset app-test \
    && ctest --test-dir build/Test --output-on-failure --verbose \
         --output-junit "/workspace/${RESULT_DIR}/junit-target.xml" ${CTEST_ARGS}; \
} 2>&1 | tee "${RESULT_DIR}/ctest-target.log"
status=${PIPESTATUS[0]}
if [ -n "${HOST_UID:-}" ]; then
  chown -R "${HOST_UID}:${HOST_GID}" "${RESULT_DIR}"
fi
exit $status
