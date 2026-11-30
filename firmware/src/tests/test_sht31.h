/*!
 * \file
 * \brief SHT31 driver on-target test declarations.
 */

#ifndef TEST_SHT31_H_
#define TEST_SHT31_H_

/*! \brief Raw to degC / %RH conversion with datasheet corner values, compiled for the target */
void TestSht31_ConversionOnTarget(void);

/*! \brief CRC-8 (poly 0x31, init 0xFF) with the datasheet example 0xBEEF -> 0x92 */
void TestSht31_CrcOnTarget(void);

/*! \brief Status register read over I2C: CRC checked by the driver, no command/write-CRC error bit */
void TestSht31_StatusRegister(void);

#endif /* TEST_SHT31_H_ */
