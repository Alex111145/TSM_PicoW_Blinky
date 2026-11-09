# Block diagram and responsibilities (design v1)

> Older v1 diagram, superseded by the C4 diagrams in [design/design_specification.md](../design/design_specification.md).

This diagram shows the main path from sensing to visualization and recommendation.

![System block diagram](<images/task 11.jpg>)

## Block responsibilities

### SHT3x sensor

The sensor receives a measurement request from the Pico W over the I²C bus and measures ambient temperature and relative humidity. It returns the digital measurement values to the Pico W.

### Raspberry Pi Pico W (firmware)

The firmware reads the sensor values over I²C, validates and converts them, and prepares temperature and humidity messages. It publishes the measurements to the MQTT broker over Wi-Fi, approximately every 10 seconds.

### Wi-Fi

Wi-Fi provides the wireless network connection used by the Pico W to reach the MQTT broker. It carries the firmware's MQTT traffic over the local network and does not interpret the measurement data.

### MQTT broker (Mosquitto)

The broker receives the Pico W's MQTT messages on the sensor topics and manages authenticated client connections. It forwards matching messages to subscribed clients, including the web server.

### Web server (FastAPI backend)

The backend receives MQTT messages, pairs temperature and humidity values, and stores recent readings. It provides readings and history over HTTP (`/misure`, `/api/history`) and prepares recommendations via `/raccomandazione`.

### Browser / frontend (+ LLM)

The browser receives readings and recommendation text from the web server over HTTP, then displays measurements in a chart and shows the recommendation. The LLM receives a prompt and recent-measurement summary from the backend and returns recommendation text; it is called by the backend, not directly by the browser.

## Scope note

The LLM is grouped with the browser in this v1 sketch for readability; in the running system it is an external service called by the web server. The final design (T11b) can show this service as a separate block.