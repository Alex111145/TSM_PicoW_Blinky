/*!
 * Copyright (c) 2023, Erich Styger
 *
 * SPDX-License-Identifier: BSD-3-Clause
 * \file
 * \brief SHT31 sensor hardware test.
 */

#include "platform.h"
#if PL_CONFIG_USE_UNIT_TESTS && PL_CONFIG_USE_SHT31
#include "test_sensor.h"
#include "McuSHT31.h"
#include "unity/unity.h"

void TestSensor_ReadTempHum(void) {
  float temperature;
  float humidity;
  uint8_t res;

  res = McuSHT31_ReadTempHum(&temperature, &humidity);
  TEST_ASSERT_MESSAGE(res == ERR_OK, "SHT31 read failed; check the sensor and I2C wiring");
  TEST_ASSERT_TRUE(temperature >= -40.0f && temperature <= 125.0f);
  TEST_ASSERT_TRUE(humidity >= 0.0f && humidity <= 100.0f);
}
#endif /* PL_CONFIG_USE_UNIT_TESTS && PL_CONFIG_USE_SHT31 */
