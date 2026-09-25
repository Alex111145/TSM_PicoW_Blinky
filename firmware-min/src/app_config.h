#ifndef APP_CONFIG_H_
#define APP_CONFIG_H_

#define APP_I2C_INSTANCE        i2c0
#define APP_I2C_SDA_PIN         16
#define APP_I2C_SCL_PIN         17
#define APP_I2C_BAUDRATE        (100 * 1000)
#define APP_SHT3X_I2C_ADDR      0x44

#define APP_MQTT_BROKER_PORT    1883
#define APP_MQTT_CLIENT_ID      "picow-tsm"
#define APP_MQTT_TOPIC          "tsm/picow/sht3x"
#define APP_MQTT_KEEPALIVE_S    60

#define APP_MEASURE_PERIOD_MS   5000
#define APP_WIFI_TIMEOUT_MS     10000

#endif
