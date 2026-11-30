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
#include "McuRTOS.h"
#include <math.h>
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

void TestSensor_Stability(void) {
  float t1, h1, t2, h2;

  TEST_ASSERT_EQUAL_UINT8_MESSAGE(ERR_OK, McuSHT31_ReadTempHum(&t1, &h1), "first SHT31 read failed");
  vTaskDelay(pdMS_TO_TICKS(300)); /* sensor sits still on the bench: values shall barely change */
  TEST_ASSERT_EQUAL_UINT8_MESSAGE(ERR_OK, McuSHT31_ReadTempHum(&t2, &h2), "second SHT31 read failed");
  TEST_ASSERT_TRUE_MESSAGE(fabsf(t2 - t1) < 1.0f, "temperature changed more than 1.0 degC in 300 ms");
  TEST_ASSERT_TRUE_MESSAGE(fabsf(h2 - h1) < 5.0f, "humidity changed more than 5 %RH in 300 ms");
}
#endif /* PL_CONFIG_USE_UNIT_TESTS && PL_CONFIG_USE_SHT31 */
