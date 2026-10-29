set(FIRMWARE_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../..")
set(REPOSITORY_ROOT "${FIRMWARE_ROOT}/..")

add_executable(firmware_tests
  "${FIRMWARE_ROOT}/McuLib/unity/unity.c"
  "${CMAKE_CURRENT_LIST_DIR}/test_runner.c"
  "${FIRMWARE_ROOT}/src/tests/test_sht3x.c"
  "${FIRMWARE_ROOT}/src/tests/test_mqtt_payload.c"
  "${REPOSITORY_ROOT}/firmware-min/src/sht3x_conv.c"
  "${REPOSITORY_ROOT}/firmware-min/src/mqtt_payload.c"
)

target_include_directories(firmware_tests PRIVATE
  "${FIRMWARE_ROOT}/McuLib"
  "${REPOSITORY_ROOT}/firmware-min/src"
)

add_test(NAME FirmwareTests COMMAND firmware_tests)
