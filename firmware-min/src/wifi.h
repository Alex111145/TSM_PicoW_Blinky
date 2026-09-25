#ifndef WIFI_H_
#define WIFI_H_

#include <stdbool.h>

bool wifi_init(void);

bool wifi_connect(const char *ssid, const char *password, unsigned timeout_ms);

bool wifi_is_connected(void);

#endif
