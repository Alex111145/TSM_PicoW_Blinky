# TSM_PicoW_Sensor
Project using the PicoW board with VS Code, implementing a sensor application.

## Build
Project has `Debug`, `Release` and `Test` targets, using CMake Presets. 

Configure:
```
cmake --list-presets
cmake --preset Debug
cmake --preset Release
cmake --preset Test
```

Build:
```
cmake --build --list-presets
cmake --build --preset app-debug
cmake --build --preset app-release
cmake --build --preset app-test
```

Test:
```
cmake --preset Test
cmake --build --preset app-test
ctest --test-dir build/Test --output-on-failure --verbose
```

`Test` is the on-target preset. It requires a Pico W, a J-Link probe, SEGGER J-Run on `PATH`, and an SHT31 sensor connected to I2C0 (GP16 SDA, GP17 SCL). CTest runs the `Led`, `Sensor`, `DNS`, `Mqtt` and `Sht31` Unity groups through J-Run/RTT (they include negative tests, one of them with FFF; see `src/tests/README.md`) and reports a failed Unity result as a failed CTest. Connect the J-Link over USB, or set `PICO_SEGGER_IP` to the J-Link Remote Server address before configuring if using a remote probe.

To run the host-side Unity tests without hardware, use:
```
cmake --preset HostTest
cmake --build build/HostTest
ctest --test-dir build/HostTest --output-on-failure
```
