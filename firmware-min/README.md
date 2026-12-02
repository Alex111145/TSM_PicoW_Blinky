# firmware-min

Our first minimal firmware for Phases 3-5: SHT3x driver, WiFi, MQTT client. It is not deployed: the firmware on the board is `../firmware/`. Its conversion, CRC and payload code is checked by the host tests (`../firmware/src/tests/host/`, CI job `firmware-host-test`); the same functions of `firmware/` are checked on the board by the on-target tests. Copy `src/credentials.h.example` to `src/credentials.h` and fill it in locally.
