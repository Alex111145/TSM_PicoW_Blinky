#include "mqtt_app.h"
#include "app_config.h"

#include <stdio.h>
#include <string.h>
#include "pico/cyw43_arch.h"
#include "lwip/apps/mqtt.h"
#include "lwip/ip_addr.h"

static mqtt_client_t *s_client;
static volatile bool s_connected;

static void mqtt_connection_cb(mqtt_client_t *client, void *arg, mqtt_connection_status_t status) {
  (void)client;
  (void)arg;
  s_connected = (status == MQTT_CONNECT_ACCEPTED);
  if (s_connected) {
    printf("MQTT: connected to broker\n");
  } else {
    printf("MQTT: disconnected (status %d)\n", (int)status);
  }
}

static void mqtt_pub_request_cb(void *arg, err_t err) {
  (void)arg;
  if (err != ERR_OK) {
    printf("MQTT: publish failed (err %d)\n", (int)err);
  }
}

bool mqtt_app_connect(const char *broker_ip, uint16_t port, const char *client_id,
                      const char *user, const char *password) {
  ip_addr_t addr;
  if (!ipaddr_aton(broker_ip, &addr)) {
    printf("MQTT: invalid broker IP '%s'\n", broker_ip);
    return false;
  }
  struct mqtt_connect_client_info_t ci;
  memset(&ci, 0, sizeof(ci));
  ci.client_id = client_id;
  ci.client_user = user;
  ci.client_pass = password;
  ci.keep_alive = APP_MQTT_KEEPALIVE_S;

  printf("MQTT: connecting to %s:%u...\n", broker_ip, port);
  cyw43_arch_lwip_begin();
  if (s_client == NULL) {
    s_client = mqtt_client_new();
  }
  err_t err = ERR_MEM;
  if (s_client != NULL) {
    err = mqtt_client_connect(s_client, &addr, port, mqtt_connection_cb, NULL, &ci);
  }
  cyw43_arch_lwip_end();
  if (err != ERR_OK) {
    printf("MQTT: connect error %d\n", (int)err);
    return false;
  }
  return true;
}

bool mqtt_app_is_connected(void) {
  return s_connected;
}

bool mqtt_app_publish_measurement(const char *topic, float temperature, float humidity, uint32_t seq) {
  char payload[128];
  int len = snprintf(payload, sizeof(payload),
                     "{\"device\":\"%s\",\"seq\":%lu,\"temperature\":%.2f,\"humidity\":%.2f}",
                     APP_MQTT_CLIENT_ID, (unsigned long)seq, (double)temperature, (double)humidity);
  if (len <= 0 || len >= (int)sizeof(payload) || !s_connected) {
    return false;
  }
  cyw43_arch_lwip_begin();
  err_t err = mqtt_publish(s_client, topic, payload, (u16_t)len, 0, 0, mqtt_pub_request_cb, NULL);
  cyw43_arch_lwip_end();
  if (err != ERR_OK) {
    printf("MQTT: publish error %d\n", (int)err);
    return false;
  }
  printf("MQTT: %s <- %s\n", topic, payload);
  return true;
}
