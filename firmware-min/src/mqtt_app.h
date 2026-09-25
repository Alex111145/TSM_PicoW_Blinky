#ifndef MQTT_APP_H_
#define MQTT_APP_H_

#include <stdbool.h>
#include <stdint.h>

bool mqtt_app_connect(const char *broker_ip, uint16_t port, const char *client_id,
                      const char *user, const char *password);

bool mqtt_app_is_connected(void);

bool mqtt_app_publish_measurement(const char *topic, float temperature, float humidity, uint32_t seq);

#endif
