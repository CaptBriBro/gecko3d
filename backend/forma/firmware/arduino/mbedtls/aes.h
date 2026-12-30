#pragma once
#include <cstdint>
#include <cstddef>
#define MBEDTLS_AES_ENCRYPT 1
#define MBEDTLS_AES_DECRYPT 0
#define MBEDTLS_ERR_AES_INVALID_KEY_LENGTH -0x0020
#define MBEDTLS_ERR_AES_INVALID_INPUT_LENGTH -0x0022
struct mbedtls_aes_context { int rounds; uint8_t rk[240]; };
void mbedtls_aes_init(mbedtls_aes_context *c); void mbedtls_aes_free(mbedtls_aes_context *c);
int mbedtls_aes_setkey_enc(mbedtls_aes_context *c, const unsigned char *key, unsigned bits); int mbedtls_aes_setkey_dec(mbedtls_aes_context *c, const unsigned char *key, unsigned bits);
int mbedtls_aes_crypt_ecb(mbedtls_aes_context *c, int mode, const unsigned char in[16], unsigned char out[16]);
int mbedtls_aes_crypt_cbc(mbedtls_aes_context *c, int mode, size_t n, unsigned char iv[16], const unsigned char *in, unsigned char *out);
