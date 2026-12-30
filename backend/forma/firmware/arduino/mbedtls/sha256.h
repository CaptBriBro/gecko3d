#pragma once
#include <cstdint>
#include <cstring>
struct mbedtls_sha256_context { uint32_t h[8]; uint8_t b[64]; uint64_t n; bool is224; };
void mbedtls_sha256_init(mbedtls_sha256_context *c); void mbedtls_sha256_free(mbedtls_sha256_context *c);
int mbedtls_sha256_starts(mbedtls_sha256_context *c, int is224); int mbedtls_sha256_update(mbedtls_sha256_context *c, const unsigned char *d, size_t n); int mbedtls_sha256_finish(mbedtls_sha256_context *c, unsigned char *out);
int mbedtls_sha256(const unsigned char *d, size_t n, unsigned char *out, int is224);
