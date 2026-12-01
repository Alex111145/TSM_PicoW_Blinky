/*!
 * \file
 * \brief MQTT payload tests, run on the target (soft float on the Cortex-M0+, no printf float).
 */

#include "platform.h"
#if PL_CONFIG_USE_UNIT_TESTS && PL_CONFIG_USE_MQTT_SENSOR
#include "test_mqtt_target.h"
#include "mqtt_sensor.h"
#include "unity/unity.h"
#include <string.h>
#if PL_CONFIG_USE_SHT31
  #include "McuSHT31.h"
#endif

void TestMqtt_PayloadOnTarget(void) {
  uint8_t buf[64];
  uint8_t small[17];

  MqttSensor_FormatTemperature(buf, sizeof(buf), 23.5f);
  TEST_ASSERT_EQUAL_STRING("{\"temperature\": 23.50, \"unit\": \"°C\"}", (char*)buf);
  MqttSensor_FormatTemperature(buf, sizeof(buf), -3.25f);
  TEST_ASSERT_EQUAL_STRING("{\"temperature\": -3.25, \"unit\": \"°C\"}", (char*)buf);
  MqttSensor_FormatHumidity(buf, sizeof(buf), 47.25f);
  TEST_ASSERT_EQUAL_STRING("{\"humidity\": 47.25, \"unit\": \"%\"}", (char*)buf);

  /* buffer too small: output is cut and terminated, nothing written behind the buffer */
  small[16] = 0xA5; /* canary */
  MqttSensor_FormatTemperature(small, 16, 23.5f);
  TEST_ASSERT_EQUAL_UINT32(15, strlen((char*)small));
  TEST_ASSERT_EQUAL_HEX8(0xA5, small[16]);
}

/* negative test: buffers of 1 and 5 bytes are far too small for the JSON, the output is cut, terminated, and nothing is written behind it */
void TestMqtt_PayloadBufferTooSmall(void) {
  uint8_t buf[8];
  size_t i;

  for (i=0; i<sizeof(buf); i++) {
    buf[i] = 0xA5; /* canary */
  }
  MqttSensor_FormatTemperature(buf, 1, 23.5f);
  TEST_ASSERT_EQUAL_HEX8_MESSAGE(0, buf[0], "1 byte buffer: only the terminator fits");
  TEST_ASSERT_EQUAL_HEX8_MESSAGE(0xA5, buf[1], "1 byte buffer: written behind the buffer");

  buf[5] = 0xA5;
  MqttSensor_FormatHumidity(buf, 5, 47.25f);
  TEST_ASSERT_EQUAL_STRING_MESSAGE("{\"hu", (char*)buf, "5 byte buffer: output must be cut after 4 characters");
  TEST_ASSERT_EQUAL_HEX8_MESSAGE(0xA5, buf[5], "5 byte buffer: written behind the buffer");
  TEST_ASSERT_EQUAL_HEX8_MESSAGE(0xA5, buf[7], "5 byte buffer: written behind the buffer");

  buf[5] = 0xA5;
  MqttSensor_FormatTemperature(buf, 5, -3.25f);
  TEST_ASSERT_EQUAL_STRING_MESSAGE("{\"te", (char*)buf, "5 byte buffer: output must be cut after 4 characters");
  TEST_ASSERT_EQUAL_HEX8_MESSAGE(0xA5, buf[5], "5 byte buffer: written behind the buffer");
}

#if PL_CONFIG_USE_SHT31
/* parses "[-]ii.ff" at p (exactly 2 decimals) into hundredths, returns pointer behind it or NULL */
static const char *ParseHundredths(const char *p, int32_t *hundredths) {
  bool neg = false;
  int32_t v = 0;
  int nofDigits = 0;

  if (*p == '-') {
    neg = true;
    p++;
  }
  while (*p >= '0' && *p <= '9') {
    v = v*10 + (*p - '0');
    p++;
    nofDigits++;
  }
  if (nofDigits == 0 || p[0] != '.' || p[1] < '0' || p[1] > '9' || p[2] < '0' || p[2] > '9') {
    return NULL;
  }
  v = v*100 + (p[1] - '0')*10 + (p[2] - '0');
  *hundredths = neg ? -v : v;
  return p + 3;
}

static void CheckPayload(const char *payload, const char *prefix, const char *suffix, float reading) {
  int32_t hundredths;
  const char *end;
  int32_t expected = (int32_t)(reading*100.0f);

  TEST_ASSERT_EQUAL_INT_MESSAGE(0, strncmp(payload, prefix, strlen(prefix)), "wrong JSON key");
  end = ParseHundredths(payload + strlen(prefix), &hundredths);
  TEST_ASSERT_NOT_NULL_MESSAGE(end, "value is not a number with exactly 2 decimals");
  TEST_ASSERT_INT_WITHIN_MESSAGE(1, expected, hundredths, "payload value differs from the reading");
  TEST_ASSERT_EQUAL_STRING(suffix, end);
}

void TestMqtt_PayloadFromSensor(void) {
  uint8_t buf[64];
  float temperature, humidity;

  TEST_ASSERT_EQUAL_UINT8_MESSAGE(ERR_OK, McuSHT31_ReadTempHum(&temperature, &humidity), "SHT31 read failed");
  MqttSensor_FormatTemperature(buf, sizeof(buf), temperature);
  CheckPayload((char*)buf, "{\"temperature\": ", ", \"unit\": \"°C\"}", temperature);
  MqttSensor_FormatHumidity(buf, sizeof(buf), humidity);
  CheckPayload((char*)buf, "{\"humidity\": ", ", \"unit\": \"%\"}", humidity);
}
#endif /* PL_CONFIG_USE_SHT31 */
#endif /* PL_CONFIG_USE_UNIT_TESTS && PL_CONFIG_USE_MQTT_SENSOR */
