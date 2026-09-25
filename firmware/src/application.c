/*!
 * Copyright (c) 2023-2024, Erich Styger
 *
 * SPDX-License-Identifier: BSD-3-Clause
 * \file
 * \brief Application module implementation.
 */

#include "platform.h"
#if PL_CONFIG_USE_PICO_W
  #include "pico/cyw43_arch.h"
  #include "McuPicoWiFi.h"
#endif
#include "application.h"
#include "hardware/watchdog.h"
#include "McuRTOS.h"
#include "McuLog.h"
#include "McuUtility.h"
#include "McuLED.h"
#include "leds.h"
#if PL_CONFIG_USE_BUTTONS && !PL_CONFIG_USE_BUTTONS_IRQ
  #include "buttons.h"
  #include "debounce.h"
#endif
#if PL_CONFIG_USE_OLED
  #include "oled.h"
#endif
#if PL_CONFIG_USE_GCOV
  #include "McuCoverage.h"
#endif
#if PL_CONFIG_USE_GPROF
  #include "profile_test.h"
#endif
#include <stdio.h>
#if MCU_MQTT_CLIENT_CONFIG_ENABLED
  #include "McuMqttClient.h"
#endif
#if PL_CONFIG_USE_SENSOR
  #include "mqtt_sensor.h"
  #include "sensor.h"
#endif
#if PL_CONFIG_USE_WATCHDOG
  #include "McuWatchdog.h"
#endif

#if PL_CONFIG_USE_BUTTONS
void App_OnButtonEvent(uint32_t buttonBits, McuDbnc_EventKinds kind) {
  unsigned char buf[64];

  buf[0] = '\0';
  if (buttonBits&BTN_BIT_NAV_UP) {
    McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)"up,");
  }
  if (buttonBits&BTN_BIT_NAV_DOWN) {
    McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)"down,");
  }
  if (buttonBits&BTN_BIT_NAV_LEFT) {
    McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)"left,");
  }
  if (buttonBits&BTN_BIT_NAV_RIGHT) {
    McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)"right,");
  }
  if (buttonBits&BTN_BIT_NAV_CENTER) {
    McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)"center,");
  }
  switch(kind) {
    case MCUDBNC_EVENT_PRESSED:             McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)" pressed"); break;
    case MCUDBNC_EVENT_PRESSED_REPEAT:      McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)" pressed repeat"); break;
    case MCUDBNC_EVENT_LONG_PRESSED:        McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)" long pressed"); break;
    case MCUDBNC_EVENT_LONG_PRESSED_REPEAT: McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)" long pressed repeat"); break;
    case MCUDBNC_EVENT_RELEASED:            McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)" released"); break;
    case MCUDBNC_EVENT_LONG_RELEASED:       McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)" long released"); break;
    case MCUDBNC_EVENT_END:                 McuUtility_strcat(buf, sizeof(buf), (const unsigned char*)" end"); break;
    default: break;
  } /* switch */
  if (buf[0]!='\0') {
    McuLog_info((char*)buf);
  #if PL_CONFIG_USE_OLED
    //OLED_SendText(buf);
  #endif
  }
}
#endif

static void AppTask(void *pv) {
  uint32_t ms = 0;
  volatile bool dumpCoverage = true;

#if PL_CONFIG_USE_PICO_W && PL_CONFIG_USE_LEDS
  Leds_InitFromTask(); /* needed for the on-board Pico-W LED */
#endif
  for(;;) {
  #if PL_CONFIG_USE_BUTTONS && !PL_CONFIG_USE_BUTTONS_IRQ
    /*! \TODO if enabled WiFi, it triggers GPIO button interrupts? Doing polling instead */
    uint32_t buttons;

    buttons = BTN_GetButtons();
    if (buttons!=0) { /* poll buttons */
      Debounce_StartDebounce(buttons);
    }
    vTaskDelay(pdMS_TO_TICKS(20));
    ms += 20;
  #else
    vTaskDelay(pdMS_TO_TICKS(1000));
    ms += 1000;
  #endif
  #if PL_CONFIG_USE_GCOV
    if (dumpCoverage && ms>5*1000) {
      vTaskEndScheduler(); /* exit scheduler to write coverage information */
    }
  #endif
  #if PL_CONFIG_USE_GPROF
    gprof_test();
    if (ms>5*1000) {
        vTaskEndScheduler();
    }
  #endif
  }
}

#if MCU_MQTT_CLIENT_CONFIG_ENABLED

static TaskHandle_t mqttTaskHandle = NULL;

#define APP_WDT_TIMEOUT_MS     (5*1000)
#define APP_COMM_TIMEOUT_MS    (180*1000)

static volatile TickType_t lastCommOkTick = 0;

static void WatchdogTask(void *pv) {
  if (watchdog_caused_reboot()) {
    McuLog_warn("reboot caused by watchdog");
  }
  watchdog_enable(APP_WDT_TIMEOUT_MS, true);
  for(;;) {
    if ((xTaskGetTickCount()-lastCommOkTick) < pdMS_TO_TICKS(APP_COMM_TIMEOUT_MS)) {
      watchdog_update();
    }
    vTaskDelay(pdMS_TO_TICKS(1000));
  }
}

void App_MqttTaskResume(void) {
  if (mqttTaskHandle!=NULL) {
    vTaskResume(mqttTaskHandle);
  }
}

void App_MqttTaskSuspend(void) {
  if (mqttTaskHandle!=NULL) {
    vTaskSuspend(mqttTaskHandle);
  }
}

static void MqttTask(void *pv) {
#if PL_CONFIG_USE_SENSOR
  bool firstTime = true;
  bool isEnabled = false;
#endif
for(;;) {
#if PL_CONFIG_USE_SENSOR
    if (McuMqttClient_CanPublish()) {
      if (firstTime) {
        firstTime = false;
        isEnabled = MqttSensor_GetIsEnabled();
        MqttSensor_Publish_Enabled(isEnabled);
      }
      if (MqttSensor_GetIsEnabled()) {
        float t, h;
        h = Sensor_GetHumidity();
        t = Sensor_GetTemperature();
        if (MqttSensor_Publish_SensorValues(t, h)!=ERR_OK) {
          McuLog_error("failed publishing sensor values");
        } else {
          lastCommOkTick = xTaskGetTickCount();
        }
      } else {
        lastCommOkTick = xTaskGetTickCount();
      }
    }
#endif
    vTaskDelay(pdMS_TO_TICKS(10*1000));
  } /* for */
}
#endif /* MCU_MQTT_CLIENT_CONFIG_ENABLED */

void App_Init(void) {
#if PL_CONFIG_USE_APP_TASK
  if (xTaskCreate(
      AppTask,  /* pointer to the task */
      "App", /* task name for kernel awareness debugging */
      1500/sizeof(StackType_t), /* task stack size */
      (void*)NULL, /* optional task startup argument */
      tskIDLE_PRIORITY+2,  /* initial priority */
      (TaskHandle_t*)NULL /* optional task handle to create */
    ) != pdPASS)
  {
    McuLog_fatal("Failed creating task");         // GCOVR_EXCL_LINE
    for(;;){} /* error! probably out of memory */ // GCOVR_EXCL_LINE
  }
#endif /* PL_CONFIG_USE_APP_TASK */
#if MCU_MQTT_CLIENT_CONFIG_ENABLED
  if (xTaskCreate(
      MqttTask,  /* pointer to the task */
      "mqtt", /* task name for kernel awareness debugging */
      4*1024/sizeof(StackType_t), /* task stack size */
      (void*)NULL, /* optional task startup argument */
      tskIDLE_PRIORITY+2,  /* initial priority */
      &mqttTaskHandle /* optional task handle to create */
    ) != pdPASS)
  {
    McuLog_fatal("Failed creating MQTT task");
    for(;;){} /* error! probably out of memory */
  }
  if (xTaskCreate(WatchdogTask, "wdt", 1024/sizeof(StackType_t), NULL, tskIDLE_PRIORITY+1, NULL) != pdPASS) {
    McuLog_fatal("Failed creating watchdog task");
    for(;;){}
  }
#endif /* MCU_MQTT_CLIENT_CONFIG_ENABLED */
}
