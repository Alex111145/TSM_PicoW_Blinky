/*!
 * Copyright (c) 2019-2023, Erich Styger
 *
 * SPDX-License-Identifier: BSD-3-Clause
 * \file
 * \brief OLED display module interface.
 */

#ifndef OLED_H_
#define OLED_H_

#include "platform.h"

#ifdef __cplusplus
extern "C" {
#endif

#if PL_CONFIG_USE_OLED

#if PL_CONFIG_USE_BUTTONS
  #include "buttons.h"
  #include "McuDebounce.h"

  /*!
   * \brief Button event callback used by the OLED module.
   * \param button Button that caused the event.
   * \param kind Debounce event kind.
   */
  void OLED_OnButtonEvent(BTN_Buttons_e button, McuDbnc_EventKinds kind);
#endif

/*!
 * \brief Display a text string on the OLED.
 * \param text Zero-terminated text string.
 */
void OLED_SendText(const char *text);

/*! \brief Initialize the OLED module. */
void OLED_Init(void);
/*! \brief De-initialize the OLED module. */
void OLED_Deinit(void);

#endif /* PL_CONFIG_USE_OLED */

#ifdef __cplusplus
}  /* extern "C" */
#endif

#endif /* OLED_H_ */
