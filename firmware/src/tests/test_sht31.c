/*!
 * \file
 * \brief SHT31 driver tests, run on the target (integer math and soft float of the Cortex-M0+).
 */

#include "platform.h"
#if PL_CONFIG_USE_UNIT_TESTS && PL_CONFIG_USE_SHT31
#include "test_sht31.h"
#include "McuSHT31.h"
#include "unity/unity.h"

void TestSht31_ConversionOnTarget(void) {
  /* the driver uses 65536 instead of 65535 as divisor: tolerance 0.02 */
  TEST_ASSERT_FLOAT_WITHIN(0.02f, -45.0f, McuSHT31_RawToCelsius(0x0000));
  TEST_ASSERT_FLOAT_WITHIN(0.02f, 42.5f, McuSHT31_RawToCelsius(0x8000));
  TEST_ASSERT_FLOAT_WITHIN(0.02f, 130.0f, McuSHT31_RawToCelsius(0xFFFF));
  TEST_ASSERT_FLOAT_WITHIN(0.02f, -10.0f, McuSHT31_RawToCelsius(13107));
  TEST_ASSERT_FLOAT_WITHIN(0.02f, 0.0f, McuSHT31_RawToHumidity(0x0000));
  TEST_ASSERT_FLOAT_WITHIN(0.02f, 50.0f, McuSHT31_RawToHumidity(0x8000));
  TEST_ASSERT_FLOAT_WITHIN(0.02f, 100.0f, McuSHT31_RawToHumidity(0xFFFF));
}

void TestSht31_CrcOnTarget(void) {
  const uint8_t datasheet[] = {0xBE, 0xEF}; /* example of the Sensirion datasheet: CRC 0x92 */
  const uint8_t zero[] = {0x00, 0x00};

  TEST_ASSERT_EQUAL_HEX8(0x92, McuSHT31_CalcCRC8(datasheet, sizeof(datasheet)));
  TEST_ASSERT_EQUAL_HEX8(0x81, McuSHT31_CalcCRC8(zero, sizeof(zero)));
  TEST_ASSERT_EQUAL_HEX8(0xFF, McuSHT31_CalcCRC8(zero, 0)); /* no data: init value */
}

void TestSht31_StatusRegister(void) {
  uint16_t status = 0xFFFF;

  TEST_ASSERT_EQUAL_UINT8_MESSAGE(ERR_OK, SHT31_ReadStatus(&status), "status read failed (I2C or CRC)");
  TEST_ASSERT_EQUAL_HEX16_MESSAGE(0, status & ((1<<1) | (1<<0)), "sensor reports command or write-CRC error");
}
#endif /* PL_CONFIG_USE_UNIT_TESTS && PL_CONFIG_USE_SHT31 */
