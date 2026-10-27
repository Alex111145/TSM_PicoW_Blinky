#include "mqtt_payload.h"
#include "unity/unity.h"

#include <string.h>

void test_mqtt_payload(void) {
  char payload[128];
  const char expected[] =
      "{\"device\":\"picow-tsm\",\"seq\":42,\"temperature\":23.50,\"humidity\":47.25}";
  int len = mqtt_payload_format_measurement(payload, sizeof(payload), "picow-tsm",
                                            23.5f, 47.25f, 42);

  TEST_ASSERT_EQUAL_INT((int)strlen(expected), len);
  TEST_ASSERT_EQUAL_STRING(expected, payload);
  TEST_ASSERT_EQUAL_INT(-1, mqtt_payload_format_measurement(payload, 1, "picow-tsm",
                                                            23.5f, 47.25f, 42));
  TEST_ASSERT_EQUAL_INT(-1, mqtt_payload_format_measurement(NULL, sizeof(payload), "picow-tsm",
                                                            23.5f, 47.25f, 42));
}
