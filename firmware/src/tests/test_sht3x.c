#include "sht3x_conv.h"
#include "unity/unity.h"

void test_temperature_conversion(void) {
  TEST_ASSERT_FLOAT_WITHIN(0.01f, -45.0f, sht3x_raw_to_celsius(0));
  TEST_ASSERT_FLOAT_WITHIN(0.01f, -10.0f, sht3x_raw_to_celsius(13107));
  TEST_ASSERT_FLOAT_WITHIN(0.01f, 42.5f, sht3x_raw_to_celsius(32768));
  TEST_ASSERT_FLOAT_WITHIN(0.01f, 130.0f, sht3x_raw_to_celsius(UINT16_MAX));
}

void test_humidity_conversion(void) {
  TEST_ASSERT_FLOAT_WITHIN(0.01f, 0.0f, sht3x_raw_to_humidity(0));
  TEST_ASSERT_FLOAT_WITHIN(0.01f, 50.0f, sht3x_raw_to_humidity(32768));
  TEST_ASSERT_FLOAT_WITHIN(0.01f, 100.0f, sht3x_raw_to_humidity(UINT16_MAX));
}

void test_sht3x_crc(void) {
  const uint8_t sample[] = {0xBE, 0xEF};
  TEST_ASSERT_EQUAL_HEX8(0x92, sht3x_crc8(sample, sizeof(sample)));
}
