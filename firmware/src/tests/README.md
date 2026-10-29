# tests

The tests in `test_sht3x.c` and `test_mqtt_payload.c` run against the pure conversion and payload-formatting code in `firmware-min/src/`. They run on the host without connecting a Pico W:

```sh
cd firmware
cmake --preset HostTest
cmake --build build/HostTest
ctest --test-dir build/HostTest --output-on-failure
```

The host suite has four Unity tests covering temperature and humidity conversion (including intermediate values and a negative temperature), CRC-8, and MQTT payload formatting (including invalid buffers).

The existing `Test` preset is retained for on-target tests. It cross-compiles the course firmware and CTest uses J-Run/J-Link to run the `Led`, `Sensor`, and `DNS` groups on a Pico W. Configure and build it with `cmake --preset Test` and `cmake --build --preset app-test`; run it with `ctest --test-dir build/Test` when the Pico W and J-Link are connected.
