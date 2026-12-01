# tests

The tests in `test_sht3x.c` and `test_mqtt_payload.c` run against the pure conversion and payload-formatting code in `firmware-min/src/`. They run on the host without connecting a Pico W:

```sh
cd firmware
cmake --preset HostTest
cmake --build build/HostTest
ctest --test-dir build/HostTest --output-on-failure
```

The host suite has four Unity tests covering temperature and humidity conversion (including intermediate values and a negative temperature), CRC-8, and MQTT payload formatting (including invalid buffers).

The `Test` preset cross-compiles the firmware for the Pico W. CTest invokes J-Run with RTT to run the `Led`, `Sensor`, `DNS`, `Mqtt`, and `Sht31` Unity groups on the board; J-Run reports the Unity pass/fail marker back to CTest. The `Sensor`, `Mqtt`, and `Sht31` groups read the SHT31, so connect it to I2C0 (GP16 SDA, GP17 SCL). Each CTest name is also the argument passed to the firmware (`--args "sensor"`) and selects the group in `tests.c`.

Run these commands from the `firmware` directory with SEGGER J-Run available on `PATH` and the J-Link connected to the Pico W over USB:

```sh
cmake --preset Test
cmake --build --preset app-test
ctest --test-dir build/Test --output-on-failure --verbose
```

For a remote J-Link, set `PICO_SEGGER_IP` to the J-Link Remote Server address before running CMake configuration. To list or run an individual test, use `ctest --test-dir build/Test -N` or `ctest --test-dir build/Test -R Sensor --output-on-failure --verbose`.

## On-target tests

| CTest group | Test (file:function) | What it checks |
| --- | --- | --- |
| `Led` | `test_leds.c:TestLeds_OnOff` | Blue, red and green LED can be switched on and off and report the state. |
| `Led` | `test_leds.c:TestLeds_Toggle` | Toggling each LED flips its state twice back to the start state. |
| `Sensor` | `test_sensor.c:TestSensor_ReadTempHum` | One SHT31 read over I2C returns `ERR_OK`, -40..125 degC and 0..100 %RH. |
| `Sensor` | `test_sensor.c:TestSensor_Stability` | Two reads 300 ms apart (sensor at rest): \|dT\| < 1.0 degC and \|dRH\| < 5 %RH. |
| `DNS` | `test_dns_resolver.c:TestDnsResolver_Test` | `McuDnsResolver_ResolveName("127.0.0.1")` needs no lookup and returns that address (course framework). |
| `DNS` | `test_dns_resolver.c:TestDnsResolver_EmptyNameFails` | Negative test with FFF: `McuDnsResolver_ResolveName("")` returns a negative error (lwIP rejects the empty host name with `ERR_ARG` before any network access), `dns_response_received` is false, `dns_request_sent` stays true (error marker) and the callback, replaced by the fake `TestDns_FoundCb` (`FAKE_VOID_FUNC`), is called 0 times. Needs no WiFi. |
| `Mqtt` | `test_mqtt_target.c:TestMqtt_PayloadOnTarget` | The firmware payload builders `MqttSensor_FormatTemperature/Humidity` give the exact JSON (`{"temperature": 23.50, "unit": "°C"}`, negative value, `{"humidity": 47.25, "unit": "%"}`), with soft float on the Cortex-M0+, and cut a too small buffer without overrun. |
| `Mqtt` | `test_mqtt_target.c:TestMqtt_PayloadBufferTooSmall` | Negative test: `MqttSensor_FormatTemperature/Humidity` with a 1 and a 5 byte buffer: output is cut (`""` and `{"hu` / `{"te`), always zero-terminated, canary bytes behind the buffer stay untouched. |
| `Mqtt` | `test_mqtt_target.c:TestMqtt_PayloadFromSensor` | Payload built from a real SHT31 reading: expected JSON keys and unit, exactly 2 decimals, value equal to the reading (+/-0.01). |
| `Sht31` | `test_sht31.c:TestSht31_ConversionOnTarget` | `McuSHT31_RawToCelsius/RawToHumidity` with corner values (0, 0x8000, 0xFFFF, 13107): -45, 42.5, 130, -10 degC and 0, 50, 100 %RH, compiled for the target. |
| `Sht31` | `test_sht31.c:TestSht31_CrcOnTarget` | `McuSHT31_CalcCRC8` with the datasheet example 0xBEEF -> 0x92, 0x0000 -> 0x81 and the empty input -> 0xFF. |
| `Sht31` | `test_sht31.c:TestSht31_StatusRegister` | `SHT31_ReadStatus` over I2C succeeds (CRC checked by the driver) and the command-status and write-CRC bits are 0. |

The two negative tests (`TestDnsResolver_EmptyNameFails`, `TestMqtt_PayloadBufferTooSmall`) need no network and no sensor. `TestDnsResolver_EmptyNameFails` is the first own test that uses FFF (`fff.h`, `DEFINE_FFF_GLOBALS` in `test_dns_resolver.c`): it installs a faked callback with `McuDnsResolver_SetDnsFoundCallback` and checks `TestDns_FoundCb_fake.call_count`. It runs last in the `DNS` group because the fake replaces the real callback (every CTest group is a separate J-Run start of the firmware). The test task has a 3 KB stack.

`McuSHT31_CalcCRC8`, `McuSHT31_RawToCelsius`, `McuSHT31_RawToHumidity`, `MqttSensor_FormatTemperature` and `MqttSensor_FormatHumidity` are the former inline code of `McuSHT31_ReadTempHum` and `MqttSensor_Publish_SensorValues`, split out unchanged so that the target tests can call them directly.

## Run in Docker

The on-target tests also run inside the devcontainer image (`firmware/.devcontainer/Dockerfile`: CMake, Ninja, Arm GCC 15.2.1, Pico SDK 2.3.0, SEGGER J-Link V9.52 with J-Run). The Pico W and the J-Link stay on the PC; the container reaches the J-Link Remote Server on the host through `host.docker.internal` (`PICO_SEGGER_IP` in `.devcontainer/devcontainer.env`, default `192.168.65.254`).

1. Plug in the Pico W with the J-Link and the SHT31.
2. On the host, start `JLinkRemoteServerCL` (Windows) or `JLinkRemoteServerCLExe` (Linux) without arguments.
3. Run the script from the repository root:

```sh
firmware/scripts/run-target-tests-docker.sh                 # Linux / macOS / Git Bash
.\firmware\scripts\run-target-tests-docker.ps1               # Windows PowerShell
```

Options: `PICO_SEGGER_IP=<ip>` (bash) or `-SeggerIp <ip>` (PowerShell) overrides the address in the env file; `CTEST_ARGS="-R Sensor"` (bash) or `-CtestArgs '-R Sensor'` (PowerShell) runs one group only.

The script builds the image (tag `tsm-picow-sensor-dev`), starts the container with `firmware/` mounted at `/workspace` and the build folder in the Docker volume `tsm-picow-sensor-build` (a host `build/` folder is not touched), and `scripts/run-target-tests-inside.sh` runs `cmake --preset Test`, `cmake --build --preset app-test` and `ctest --test-dir build/Test --output-on-failure --verbose --output-junit ...`. Log and JUnit report are saved to `firmware/test-results/<date>-docker/` (`ctest-target.log`, `junit-target.xml`); the exit code is the CTest result.

Notes: the Dockerfile removes the J-Link post-install script, so `JRun` may not be linked into `/usr/bin`; the inner script adds `/opt/SEGGER/JLink` to `PATH` and stops with exit code 3 if `JRun` is still missing. The J-Link version in the image (V9.52) should be close to the Remote Server on the host; our run of 30 Nov worked with V9.80 on the host.
