#pragma once
#include <cstdint>
#include <cstring>
struct mbedtls_sha1_context { uint32_t h[5]; uint8_t b[64]; uint64_t n; };
void mbedtls_sha1_init(mbedtls_sha1_context *c); void mbedtls_sha1_free(mbedtls_sha1_context *c);
int mbedtls_sha1_starts(mbedtls_sha1_context *c); int mbedtls_sha1_update(mbedtls_sha1_context *c, const unsigned char *d, size_t n); int mbedtls_sha1_finish(mbedtls_sha1_context *c, unsigned char *out);
int mbedtls_sha1(const unsigned char *d, size_t n, unsigned char *out);
