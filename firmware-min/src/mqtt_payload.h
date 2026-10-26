#ifndef MQTT_PAYLOAD_H_
#define MQTT_PAYLOAD_H_

#include <stddef.h>
#include <stdint.h>

int mqtt_payload_format_measurement(char *buffer, size_t buffer_size, const char *device,
                                    float temperature, float humidity, uint32_t seq);

#endif
