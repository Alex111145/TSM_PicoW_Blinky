#include <stdio.h>
#include "pico/stdlib.h"
#include "pico/cyw43_arch.h"

static int scan_result(void *env, const cyw43_ev_scan_result_t *result) {
  (void)env;
  if (result != NULL) {
    printf("ssid: %-32s rssi: %4d chan: %3d mac: %02x:%02x:%02x:%02x:%02x:%02x sec: %u\n",
           result->ssid, result->rssi, result->channel,
           result->bssid[0], result->bssid[1], result->bssid[2],
           result->bssid[3], result->bssid[4], result->bssid[5], result->auth_mode);
  }
  return 0;
}

int main(void) {
  stdio_init_all();
  if (cyw43_arch_init() != 0) {
    printf("cyw43_arch_init failed\n");
    return 1;
  }
  cyw43_arch_enable_sta_mode();
  for (;;) {
    cyw43_wifi_scan_options_t opts = {0};
    printf("\n--- WiFi scan start ---\n");
    if (cyw43_wifi_scan(&cyw43_state, &opts, NULL, scan_result) == 0) {
      while (cyw43_wifi_scan_active(&cyw43_state)) {
        cyw43_arch_poll();
        sleep_ms(10);
      }
      printf("--- WiFi scan done ---\n");
    } else {
      printf("scan failed\n");
    }
    sleep_ms(10000);
  }
}
