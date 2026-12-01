/*!
 * Copyright (c) 2023, Erich Styger
 *
 * SPDX-License-Identifier: BSD-3-Clause
 * \file
 * \brief DNS resolver unit tests.
 */

#include "platform.h"
#if PL_CONFIG_USE_UNIT_TESTS
#include "test_dns_resolver.h"
#include "McuUtility.h"
#include "McuDnsResolver.h"
#include "unity/unity.h"
#include "fff.h"

DEFINE_FFF_GLOBALS;
FAKE_VOID_FUNC(McuDnsResolver_Init);
/* fake of the 'DNS found' callback: lets the test see whether the resolver calls it */
FAKE_VOID_FUNC(TestDns_FoundCb, const char*, const ip_addr_t*, void*);

/* setter is defined in McuDnsResolver.c, but not declared in the header */
void McuDnsResolver_SetDnsFoundCallback(void (*callback)(const char *hostname, const ip_addr_t *ipaddr, void *arg));

void TestDnsResolver_Test(void) {
  McuDnsResolver_info_t info;
  int res;
  unsigned char buf[16];

  res = McuDnsResolver_ResolveName("127.0.0.1", &info, 0);
  TEST_ASSERT_MESSAGE(res==0, "fixed IP does not need resolving");
  ip4addr_ntoa_r(&info.resolved_addr, buf, sizeof(buf));
  TEST_ASSERT(McuUtility_strcmp(buf, "127.0.0.1")==0);
}

/* negative test: an empty host name is rejected by lwIP (ERR_ARG) before any network access, so this works without WiFi */
void TestDnsResolver_EmptyNameFails(void) {
  McuDnsResolver_info_t info;
  int res;

  RESET_FAKE(TestDns_FoundCb);
  FFF_RESET_HISTORY();
  McuDnsResolver_SetDnsFoundCallback(TestDns_FoundCb); /* this test run replaces the real callback; no later test in the DNS group needs it */
  info.dns_request_sent = false;
  info.dns_response_received = true; /* the resolver has to reset both flags */

  res = McuDnsResolver_ResolveName("", &info, 0);
  TEST_ASSERT_MESSAGE(res<0, "empty host name must be reported as error");
  TEST_ASSERT_FALSE_MESSAGE(info.dns_response_received, "no response expected for a rejected request");
  TEST_ASSERT_TRUE_MESSAGE(info.dns_request_sent, "request flag stays set, so the caller sees the error");
  TEST_ASSERT_EQUAL_UINT_MESSAGE(0, TestDns_FoundCb_fake.call_count, "callback must not be called for a request that failed at once");
}

#endif /* PL_CONFIG_USE_UNIT_TESTS */