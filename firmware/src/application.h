/*!
 * Copyright (c) 2023-2024, Erich Styger
 *
 * SPDX-License-Identifier: BSD-3-Clause
 * \file
 * \brief Application module interface.
 */

#ifndef __APPLICATION_H__
#define __APPLICATION_H__

#include "platform.h"
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#if PL_CONFIG_USE_BUTTONS
  #include "buttons.h"
  #include "McuDebounce.h"

  /*!
   * \brief Button event callback used by the application.
   * \param buttonBits Button bit mask, e.g. BTN_BIT_NAV_UP.
   * \param kind Debounce event kind.
   */
  void App_OnButtonEvent(uint32_t buttonBits, McuDbnc_EventKinds kind);
#endif

/*!
 * \brief Get current sensor values.
 * \param temperature Pointer to temperature output value.
 * \param humidity Pointer to humidity output value.
 * \return Error code, ERR_OK on success.
 */
uint8_t App_GetSensorValues(float *temperature, float *humidity);

#if PL_CONFIG_USE_SHELL
  #include "McuShell.h"
  /*!
   * \brief Command line parser for the application module.
   * \param cmd Command string.
   * \param handled Set to true if command was handled.
   * \param io Shell I/O interface.
   * \return Error code, ERR_OK on success.
   */
  uint8_t App_ParseCommand(const unsigned char *cmd, bool *handled, const McuShell_StdIOType *io);
#endif

#if MCU_MQTT_CLIENT_CONFIG_ENABLED
  /*! \brief Resume the MQTT task. */
  void App_MqttTaskResume(void);
  /*! \brief Suspend the MQTT task. */
  void App_MqttTaskSuspend(void);
#endif

/*! \brief Initialize the application module. */
void App_Init(void);

#ifdef __cplusplus
}  /* extern "C" */
#endif

#endif /* __APPLICATION_H__ */
