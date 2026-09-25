/*!
 * Copyright (c) 2025, Erich Styger
 *
 * SPDX-License-Identifier: BSD-3-Clause
 * \file
 * \brief MQTT sensor module interface.
 */

#ifndef MQTT_SENSOR_H_
#define MQTT_SENSOR_H_

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>
#include <stdbool.h>

/*! \brief IDs of MQTT topics handled by this module. */
typedef enum topic_ID_e {
  Topic_ID_None,
  Topic_ID_Sensor_Enable,
  Topic_ID_Sensor_Temperature,
  Topic_ID_Sensor_Humidity,
} topic_ID_e;

/*! \brief Returns whether sensor publishing is currently enabled. */
bool MqttSensor_GetIsEnabled(void);

/*!
 * \brief Publish sensor enabled/disabled state.
 * \param isEnabled true to enable sensor publishing.
 * \return MQTT client status code.
 */
int MqttSensor_Publish_Enabled(bool isEnabled);

/*!
 * \brief Publish temperature and humidity sensor values.
 * \param temperature Temperature value in degree C.
 * \param humidity Relative humidity in percent.
 * \return MQTT client status code.
 */
int MqttSensor_Publish_SensorValues(float temperature, float humidity);

/*! \brief Initialize the MQTT sensor module. */
void MqttSensor_Init(void);

#ifdef __cplusplus
}  /* extern "C" */
#endif

#endif /* MQTT_SENSOR_H_ */