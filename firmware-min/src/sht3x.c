#include "sht3x.h"
#include "sht3x_conv.h"

#include <stdio.h>
#include "pico/stdlib.h"

#define SHT3X_CMD_MEAS_HIGHREP   0x2400
#define SHT3X_CMD_SOFT_RESET     0x30A2
#define SHT3X_MEAS_DURATION_MS   16
#define SHT3X_I2C_TIMEOUT_US     10000
#define SHT3X_SCAN_TIMEOUT_US    2000

static i2c_inst_t *s_i2c;
static uint8_t s_addr;

static int sht3x_write_cmd(uint16_t cmd) {
  uint8_t buf[2] = {(uint8_t)(cmd >> 8), (uint8_t)(cmd & 0xFF)};
  return i2c_write_timeout_us(s_i2c, s_addr, buf, sizeof(buf), false, SHT3X_I2C_TIMEOUT_US);
}

bool sht3x_init(i2c_inst_t *i2c, uint sda_pin, uint scl_pin, uint baudrate, uint8_t addr) {
  s_i2c = i2c;
  s_addr = addr;
  i2c_init(s_i2c, baudrate);
  gpio_set_function(sda_pin, GPIO_FUNC_I2C);
  gpio_set_function(scl_pin, GPIO_FUNC_I2C);
  gpio_pull_up(sda_pin);
  gpio_pull_up(scl_pin);
  sleep_ms(2);
  if (sht3x_soft_reset() != SHT3X_OK) {
    return false;
  }
  sleep_ms(2);
  return true;
}

sht3x_status_t sht3x_soft_reset(void) {
  return sht3x_write_cmd(SHT3X_CMD_SOFT_RESET) == 2 ? SHT3X_OK : SHT3X_ERR_I2C;
}

sht3x_status_t sht3x_read(float *temperature, float *humidity) {
  uint8_t frame[6];

  if (sht3x_write_cmd(SHT3X_CMD_MEAS_HIGHREP) != 2) {
    return SHT3X_ERR_I2C;
  }
  sleep_ms(SHT3X_MEAS_DURATION_MS);
  if (i2c_read_timeout_us(s_i2c, s_addr, frame, sizeof(frame), false, SHT3X_I2C_TIMEOUT_US) != (int)sizeof(frame)) {
    return SHT3X_ERR_I2C;
  }
  if (sht3x_parse_frame(frame, temperature, humidity) != 0) {
    return SHT3X_ERR_CRC;
  }
  return SHT3X_OK;
}

void sht3x_i2c_scan(void) {
  uint8_t dummy;
  int found = 0;
  printf("I2C scan:");
  for (uint8_t addr = 0x08; addr < 0x78; addr++) {
    if (i2c_read_timeout_us(s_i2c, addr, &dummy, 1, false, SHT3X_SCAN_TIMEOUT_US) >= 0) {
      printf(" 0x%02X", addr);
      found++;
    }
  }
  printf(found ? "\n" : " no device found\n");
}
