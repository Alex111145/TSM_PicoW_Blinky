#!/bin/env bash

# Script file to set the needed environment variables.
# Use it with 'source <filename>' to set the variables in the current console.
export PICO_SDK_PATH="/home/erich/repos/pico-sdk"
export PICO_TOOLCHAIN_PATH="/opt/gcc-arm-none-eabi-15.2.1-1.1"
export PICO_JLINK_PATH="/opt/SEGGER/JLink"
export PICO_JLINK_GDB_SERVER="$PICO_JLINK_PATH/JLinkGDBServerCLExe"
export PICO_OPENOCD_PATH="/usr/bin"
# create an alias for gcov so it uses the embedded onw matching our toolchain. Check with 'type -a gcov'.
alias gcov=/opt/gcc-arm-none-eabi-15.2.1-1.1/bin/arm-none-eabi-gcov
# then perform build with CMake or run VS Code with 'code . -n'

