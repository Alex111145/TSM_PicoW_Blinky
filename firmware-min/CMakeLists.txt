cmake_minimum_required(VERSION 3.13)

set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

set(PICO_BOARD pico_w CACHE STRING "Board type")

if (NOT DEFINED ENV{PICO_SDK_PATH} AND NOT PICO_SDK_PATH)
  set(PICO_SDK_PATH ${CMAKE_CURRENT_LIST_DIR}/../pico-sdk)
endif()

if (NOT picotool_DIR AND EXISTS ${CMAKE_CURRENT_LIST_DIR}/../tools/picotool/picotool)
  set(picotool_DIR ${CMAKE_CURRENT_LIST_DIR}/../tools/picotool/picotool)
endif()

if (NOT pioasm_DIR AND EXISTS ${CMAKE_CURRENT_LIST_DIR}/../tools/sdk-tools/pioasm)
  set(pioasm_DIR ${CMAKE_CURRENT_LIST_DIR}/../tools/sdk-tools/pioasm)
endif()

include(pico_sdk_import.cmake)

project(tsm_picow C CXX ASM)
pico_sdk_init()

add_executable(tsm_picow
  src/main.c
  src/sht3x.c
  src/sht3x_conv.c
  src/mqtt_payload.c
  src/wifi.c
  src/mqtt_app.c
)

target_include_directories(tsm_picow PRIVATE ${CMAKE_CURRENT_LIST_DIR}/src)

target_link_libraries(tsm_picow
  pico_stdlib
  hardware_i2c
  pico_cyw43_arch_lwip_threadsafe_background
  pico_lwip_mqtt
)

pico_enable_stdio_rtt(tsm_picow 1)
pico_enable_stdio_usb(tsm_picow 1)
pico_enable_stdio_uart(tsm_picow 0)

pico_add_extra_outputs(tsm_picow)
