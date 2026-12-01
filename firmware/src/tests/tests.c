/*!
 * Copyright (c) 2023, Erich Styger
 *
 * SPDX-License-Identifier: BSD-3-Clause
 * \file
 * \brief Unit test runner implementation.
 */

#include "platform.h"
#if PL_CONFIG_USE_UNIT_TESTS
#include "tests.h"
#include "unity.h"
#include "McuUnity.h"
#include "McuRTOS.h"
#include "McuShell.h"
#include "McuRTT.h"
#include "McuUtility.h"
#include "McuLog.h"
#include "test_leds.h"
#include "test_dns_resolver.h"
#include "test_sensor.h"
#include "test_mqtt_target.h"
#include "test_sht31.h"

static void TestArgFailed(void) {
  TEST_ASSERT_MESSAGE(false, "wrong test_arg value");
}

void Tests_Run(void) {
  int nofFailures;
  int nofBytes;
  unsigned char buf[32];

  nofBytes = McuUnity_RTT_GetArgs(buf, sizeof(buf));
  UNITY_BEGIN();
  if (nofBytes>0) {
    if (McuUtility_strcmp(buf, "led")==0) {
      RUN_TEST(TestLeds_OnOff); 
      RUN_TEST(TestLeds_Toggle);
    } else if (McuUtility_strcmp(buf, "sensor")==0) {
      RUN_TEST(TestSensor_ReadTempHum);
      RUN_TEST(TestSensor_Stability);
    } else if (McuUtility_strcmp(buf, "mqtt")==0) {
      RUN_TEST(TestMqtt_PayloadOnTarget);
      RUN_TEST(TestMqtt_PayloadBufferTooSmall);
      RUN_TEST(TestMqtt_PayloadFromSensor);
    } else if (McuUtility_strcmp(buf, "sht31")==0) {
      RUN_TEST(TestSht31_ConversionOnTarget);
      RUN_TEST(TestSht31_CrcOnTarget);
      RUN_TEST(TestSht31_StatusRegister);
    } else if (McuUtility_strcmp(buf, "dns")==0) {
      RUN_TEST(TestDnsResolver_Test);
      RUN_TEST(TestDnsResolver_EmptyNameFails); /* last: it replaces the DNS found callback with a fake */
    } else {
      RUN_TEST(TestArgFailed);
     }
  } else {
    RUN_TEST(TestArgFailed);
  }
  nofFailures = UNITY_END();
#if PL_CONFIG_USE_RTT
  McuUnity_Exit_JRun_RTT(nofFailures==0);
#else
  McuUnity_Exit_LinkServer_Log(nofFailures==0);
#endif
}

static void TestTask(void *pv) {
  McuLog_info("starting test task");
  vTaskDelay(pdMS_TO_TICKS(100)); /* give sensor some time */
  Tests_Run();
  vTaskDelete(NULL); /* terminate task */
}

void Tests_Init(void) {
  if (xTaskCreate(
      TestTask,  /* pointer to the task */
      "Test", /* task name for kernel awareness debugging */
      3072/sizeof(StackType_t), /* task stack size (3 KB: the DNS error path logs, the payload tests format floats) */
      (void*)NULL, /* optional task startup argument */
      tskIDLE_PRIORITY,  /* initial priority */
      (TaskHandle_t*)NULL /* optional task handle to create */
    ) != pdPASS)
  {
    McuLog_fatal("Failed creating task");
    for(;;){} /* error! probably out of memory */
  }
}
#endif /* PL_CONFIG_USE_UNIT_TESTS */