# tests

Run the host-side Unity tests without connecting a Pico W:

```sh
cd firmware
cmake --preset Test
cmake --build build/Test
ctest --test-dir build/Test --output-on-failure
```

The tests cover SHT3x temperature/humidity conversion, CRC-8, and MQTT payload formatting.
