#ifndef SHT3X_H_
#define SHT3X_H_

#include <stdbool.h>
#include <stdint.h>
#include "hardware/i2c.h"

typedef enum {
  SHT3X_OK = 0,
  SHT3X_ERR_I2C = -1,
  SHT3X_ERR_CRC = -2,
} sht3x_status_t;

bool sht3x_init(i2c_inst_t *i2c, uint sda_pin, uint scl_pin, uint baudrate, uint8_t addr);

sht3x_status_t sht3x_read(float *temperature, float *humidity);

sht3x_status_t sht3x_soft_reset(void);

void sht3x_i2c_scan(void);

#endif
