/*!
 * Copyright (c) 2023, Erich Styger
 *
 * SPDX-License-Identifier: BSD-3-Clause
 * \file
 * \brief Sensor unit test declarations.
 */

#ifndef TEST_SENSOR_H_
#define TEST_SENSOR_H_

/*! \brief Read the SHT31 once: status OK and values inside the sensor range */
void TestSensor_ReadTempHum(void);

/*! \brief Two reads 300 ms apart: |dT| < 1.0 degC and |dRH| < 5 %RH */
void TestSensor_Stability(void);

#endif /* TEST_SENSOR_H_ */
