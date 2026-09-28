#include "platform.h"
#if PL_CONFIG_USE_UNIT_TESTS
#include <stdbool.h>
#include "test_sensor.h"
#include "McuRTOS.h"
#include "sensor.h"
#include "unity/unity.h"

#define TEST_SENSOR_TEMP_MIN      (0.0f)
#define TEST_SENSOR_TEMP_MAX      (50.0f)
#define TEST_SENSOR_HUM_MIN       (0.0f)
#define TEST_SENSOR_HUM_MAX       (100.0f)
#define TEST_SENSOR_TEMP_DELTA    (2.0f)
#define TEST_SENSOR_HUM_DELTA     (5.0f)
#define TEST_SENSOR_WAIT_MS       (5000)
#define TEST_SENSOR_POLL_MS       (100)

static bool TestSensor_WaitForData(void) {
  for (int t = 0; t < TEST_SENSOR_WAIT_MS; t += TEST_SENSOR_POLL_MS) {
    if (Sensor_GetTemperature() != 0.0f || Sensor_GetHumidity() != 0.0f) {
      return true;
    }
    vTaskDelay(pdMS_TO_TICKS(TEST_SENSOR_POLL_MS));
  }
  return false;
}

void TestSensor_Temperature(void) {
  TEST_ASSERT_TRUE_MESSAGE(TestSensor_WaitForData(), "Sensor shall deliver data");
  float t = Sensor_GetTemperature();
  TEST_ASSERT_FALSE_MESSAGE(t != t, "Temperature shall be a number");
  TEST_ASSERT_FLOAT_WITHIN_MESSAGE((TEST_SENSOR_TEMP_MAX - TEST_SENSOR_TEMP_MIN) / 2.0f,
                                   (TEST_SENSOR_TEMP_MAX + TEST_SENSOR_TEMP_MIN) / 2.0f,
                                   t, "Temperature shall be in range 0..50 C");
}

void TestSensor_Humidity(void) {
  TEST_ASSERT_TRUE_MESSAGE(TestSensor_WaitForData(), "Sensor shall deliver data");
  float h = Sensor_GetHumidity();
  TEST_ASSERT_FALSE_MESSAGE(h != h, "Humidity shall be a number");
  TEST_ASSERT_FLOAT_WITHIN_MESSAGE((TEST_SENSOR_HUM_MAX - TEST_SENSOR_HUM_MIN) / 2.0f,
                                   (TEST_SENSOR_HUM_MAX + TEST_SENSOR_HUM_MIN) / 2.0f,
                                   h, "Humidity shall be in range 0..100 %RH");
}

void TestSensor_Stable(void) {
  TEST_ASSERT_TRUE_MESSAGE(TestSensor_WaitForData(), "Sensor shall deliver data");
  float t0 = Sensor_GetTemperature();
  float h0 = Sensor_GetHumidity();
  vTaskDelay(pdMS_TO_TICKS(2000));
  float t1 = Sensor_GetTemperature();
  float h1 = Sensor_GetHumidity();
  TEST_ASSERT_FLOAT_WITHIN_MESSAGE(TEST_SENSOR_TEMP_DELTA, t0, t1, "Temperature shall be stable within 2 C");
  TEST_ASSERT_FLOAT_WITHIN_MESSAGE(TEST_SENSOR_HUM_DELTA, h0, h1, "Humidity shall be stable within 5 %RH");
}
#endif
