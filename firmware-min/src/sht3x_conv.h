#ifndef SHT3X_CONV_H_
#define SHT3X_CONV_H_

#include <stdint.h>
#include <stddef.h>

uint8_t sht3x_crc8(const uint8_t *data, size_t len);

float sht3x_raw_to_celsius(uint16_t raw);

float sht3x_raw_to_humidity(uint16_t raw);

int sht3x_parse_frame(const uint8_t frame[6], float *temperature, float *humidity);

#endif
