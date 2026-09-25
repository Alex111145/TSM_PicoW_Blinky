#include "sht3x_conv.h"

uint8_t sht3x_crc8(const uint8_t *data, size_t len) {
  uint8_t crc = 0xFF;
  for (size_t i = 0; i < len; i++) {
    crc ^= data[i];
    for (int bit = 0; bit < 8; bit++) {
      crc = (crc & 0x80) ? (uint8_t)((crc << 1) ^ 0x31) : (uint8_t)(crc << 1);
    }
  }
  return crc;
}

float sht3x_raw_to_celsius(uint16_t raw) {
  return -45.0f + 175.0f * (float)raw / 65535.0f;
}

float sht3x_raw_to_humidity(uint16_t raw) {
  return 100.0f * (float)raw / 65535.0f;
}

int sht3x_parse_frame(const uint8_t frame[6], float *temperature, float *humidity) {
  if (sht3x_crc8(&frame[0], 2) != frame[2] || sht3x_crc8(&frame[3], 2) != frame[5]) {
    return -1;
  }
  uint16_t raw_t = (uint16_t)((frame[0] << 8) | frame[1]);
  uint16_t raw_h = (uint16_t)((frame[3] << 8) | frame[4]);
  if (temperature != NULL) {
    *temperature = sht3x_raw_to_celsius(raw_t);
  }
  if (humidity != NULL) {
    *humidity = sht3x_raw_to_humidity(raw_h);
  }
  return 0;
}
