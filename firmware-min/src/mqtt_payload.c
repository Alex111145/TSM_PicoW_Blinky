#include "mqtt_payload.h"

#include <stdio.h>

int mqtt_payload_format_measurement(char *buffer, size_t buffer_size, const char *device,
                                    float temperature, float humidity, uint32_t seq) {
  if (buffer == NULL || buffer_size == 0 || device == NULL) {
    return -1;
  }

  int len = snprintf(buffer, buffer_size,
                     "{\"device\":\"%s\",\"seq\":%lu,\"temperature\":%.2f,\"humidity\":%.2f}",
                     device, (unsigned long)seq, (double)temperature, (double)humidity);
  return len > 0 && (size_t)len < buffer_size ? len : -1;
}
