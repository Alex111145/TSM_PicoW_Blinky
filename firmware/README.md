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
ctest --list-presets
ctest --test-dir build/Test -R Led_1
```

`Test` is the on-target preset and requires a Pico W and J-Link for CTest. To run the host-side Unity tests without hardware, use:
```
cmake --preset HostTest
cmake --build build/HostTest
ctest --test-dir build/HostTest --output-on-failure
```
