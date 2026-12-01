/*!
 * Copyright (c) 2023, Erich Styger
 *
 * SPDX-License-Identifier: BSD-3-Clause
 * \file
 * \brief DNS resolver unit test declarations.
 */

#ifndef _TEST_DNS_RESOLVER_H__
#define _TEST_DNS_RESOLVER_H__

/*! \brief Run DNS Resolver tests */
void TestDnsResolver_Test(void);

/*! \brief Negative test with FFF: empty host name returns an error, flags set, faked callback never called */
void TestDnsResolver_EmptyNameFails(void);

#endif /* _TEST_DNS_RESOLVER_H__ */