/*!
 * \file
 * \brief MQTT payload on-target test declarations.
 */

#ifndef TEST_MQTT_TARGET_H_
#define TEST_MQTT_TARGET_H_

/*! \brief Payload builder with known values: exact strings, 2 decimals, negative values, no buffer overrun */
void TestMqtt_PayloadOnTarget(void);

/*! \brief Negative test: buffer of 1 and 5 bytes, output is cut and terminated, canary behind the buffer untouched */
void TestMqtt_PayloadBufferTooSmall(void);

/*! \brief Payload built from a real SHT31 reading: JSON shape and value match the reading */
void TestMqtt_PayloadFromSensor(void);

#endif /* TEST_MQTT_TARGET_H_ */
