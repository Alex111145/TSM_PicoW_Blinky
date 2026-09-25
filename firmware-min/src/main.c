#include <stdio.h>
#include "pico/stdlib.h"
#include "pico/cyw43_arch.h"

#include "app_config.h"
#include "credentials.h"
#include "sht3x.h"
#include "wifi.h"
#include "mqtt_app.h"

static void led_set(bool on) {
  cyw43_arch_gpio_put(CYW43_WL_GPIO_LED_PIN, on);
}

int main(void) {
  stdio_init_all();
  sleep_ms(2000);
  printf("\n=== TSM Pico W: SHT3x -> WiFi -> MQTT ===\n");

  bool sensor_ok = sht3x_init(APP_I2C_INSTANCE, APP_I2C_SDA_PIN, APP_I2C_SCL_PIN,
                              APP_I2C_BAUDRATE, APP_SHT3X_I2C_ADDR);
  sht3x_i2c_scan();
  printf("SHT3x at 0x%02X: %s\n", APP_SHT3X_I2C_ADDR, sensor_ok ? "found" : "NOT found, check wiring");

  if (!wifi_init()) {
    for (;;) {
      tight_loop_contents();
    }
  }

  uint32_t seq = 0;
  for (;;) {
    float t, h;
    sht3x_status_t st = sht3x_read(&t, &h);
    if (st == SHT3X_OK) {
      printf("SHT3x: T=%.2f C, RH=%.2f %%\n", (double)t, (double)h);
    } else {
      printf("SHT3x: read error %d\n", (int)st);
    }

    if (!wifi_is_connected()) {
      wifi_connect(WIFI_SSID, WIFI_PASSWORD, APP_WIFI_TIMEOUT_MS);
    } else if (!mqtt_app_is_connected()) {
      mqtt_app_connect(MQTT_BROKER_IP, APP_MQTT_BROKER_PORT, APP_MQTT_CLIENT_ID,
                       MQTT_USER, MQTT_PASSWORD);
    } else if (st == SHT3X_OK) {
      mqtt_app_publish_measurement(APP_MQTT_TOPIC, t, h, seq++);
    }

    led_set(true);
    sleep_ms(50);
    led_set(false);
    sleep_ms(APP_MEASURE_PERIOD_MS - 50);
  }
}
