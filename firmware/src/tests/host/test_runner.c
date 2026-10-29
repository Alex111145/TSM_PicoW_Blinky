#include "unity/unity.h"

void test_temperature_conversion(void);
void test_humidity_conversion(void);
void test_sht3x_crc(void);
void test_mqtt_payload(void);

void setUp(void) {}
void tearDown(void) {}

int main(void) {
  UNITY_BEGIN();
  RUN_TEST(test_temperature_conversion);
  RUN_TEST(test_humidity_conversion);
  RUN_TEST(test_sht3x_crc);
  RUN_TEST(test_mqtt_payload);
  return UNITY_END();
}
