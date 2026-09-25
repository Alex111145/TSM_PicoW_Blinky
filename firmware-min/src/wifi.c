#include "wifi.h"

#include <stdio.h>
#include "pico/cyw43_arch.h"
#include "lwip/netif.h"
#include "lwip/ip4_addr.h"

static const char *wifi_link_str(int status) {
  switch (status) {
    case CYW43_LINK_DOWN:    return "down";
    case CYW43_LINK_JOIN:    return "joining";
    case CYW43_LINK_NOIP:    return "joined, no IP";
    case CYW43_LINK_UP:      return "up";
    case CYW43_LINK_FAIL:    return "failed";
    case CYW43_LINK_NONET:   return "SSID not found";
    case CYW43_LINK_BADAUTH: return "bad password";
    default:                 return "unknown";
  }
}

bool wifi_init(void) {
  if (cyw43_arch_init() != 0) {
    printf("WiFi: cyw43_arch_init failed\n");
    return false;
  }
  cyw43_arch_enable_sta_mode();
  return true;
}

bool wifi_connect(const char *ssid, const char *password, unsigned timeout_ms) {
  printf("WiFi: connecting to SSID '%s'...\n", ssid);
  int rc = cyw43_arch_wifi_connect_timeout_ms(ssid, password, CYW43_AUTH_WPA2_AES_PSK, timeout_ms);
  if (rc != 0) {
    printf("WiFi: connection failed (rc=%d, link=%s)\n", rc,
           wifi_link_str(cyw43_tcpip_link_status(&cyw43_state, CYW43_ITF_STA)));
    return false;
  }
  printf("WiFi connected, IP %s\n", ip4addr_ntoa(netif_ip4_addr(netif_default)));
  return true;
}

bool wifi_is_connected(void) {
  return cyw43_tcpip_link_status(&cyw43_state, CYW43_ITF_STA) == CYW43_LINK_UP;
}
