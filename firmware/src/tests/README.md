# tests

The tests in `test_sht3x.c` and `test_mqtt_payload.c` run against the pure conversion and payload-formatting code in `firmware-min/src/`. They run on the host without connecting a Pico W:

```sh
cd firmware
cmake --preset HostTest
cmake --build build/HostTest
ctest --test-dir build/HostTest --output-on-failure
```

The host suite has four Unity tests covering temperature and humidity conversion (including intermediate values and a negative temperature), CRC-8, and MQTT payload formatting (including invalid buffers).

The `Test` preset cross-compiles the firmware for the Pico W. CTest invokes J-Run with RTT to run the `Led`, `Sensor`, and `DNS` Unity groups on the board; J-Run reports the Unity pass/fail marker back to CTest. The `Sensor` group reads the SHT31, so connect it to I2C0 (GP16 SDA, GP17 SCL).

Run these commands from the `firmware` directory with SEGGER J-Run available on `PATH` and the J-Link connected to the Pico W over USB:

```sh
cmake --preset Test
cmake --build --preset app-test
ctest --test-dir build/Test --output-on-failure --verbose
```

For a remote J-Link, set `PICO_SEGGER_IP` to the J-Link Remote Server address before running CMake configuration. To list or run an individual test, use `ctest --test-dir build/Test -N` or `ctest --test-dir build/Test -R Sensor --output-on-failure --verbose`.
