// Plain SHA-1, SHA-256 and AES (FIPS 180-4, FIPS 197) behind the mbedtls names. For simulation only: not constant time.
#include "mbedtls/aes.h"
#include "mbedtls/sha1.h"
#include "mbedtls/sha256.h"
static uint32_t ror(uint32_t x, int n) { return x >> n | x << (32 - n); }
static uint32_t be(const uint8_t *p) { return uint32_t(p[0]) << 24 | p[1] << 16 | p[2] << 8 | p[3]; }
static void put(uint8_t *p, uint32_t v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; }
static bool prime(int n) { for (int i = 2; i * i <= n; i++) if (n % i == 0) return false; return true; }
static uint32_t root(int n, int k) {        // first 32 bits of the fraction of the k-th root, exact with integers
  unsigned __int128 lo = 0, hi = (unsigned __int128)1 << 38;
  while (hi - lo > 1) { unsigned __int128 m = (lo + hi) / 2, p, t; if (k == 2) { p = m * m; t = (unsigned __int128)n << 64; } else { p = m * m * m; t = (unsigned __int128)n << 96; } if (p <= t) lo = m; else hi = m; }
  return (uint32_t)lo;
}
static uint32_t K[64], H0[8];
static bool ready = [] { for (int n = 2, i = 0; i < 64; n++) if (prime(n)) { if (i < 8) H0[i] = root(n, 2); K[i++] = root(n, 3); } return true; }();
template <class C, class F> static void feed(C *c, const uint8_t *d, size_t n, F block) { while (n) { size_t at = c->n & 63, k = 64 - at < n ? 64 - at : n; memcpy(c->b + at, d, k); c->n += k; d += k; n -= k; if (!(c->n & 63)) block(c); } }
template <class C, class F> static void pad(C *c, F block) { uint64_t bits = c->n * 8; uint8_t x = 0x80; feed(c, &x, 1, block); x = 0; while ((c->n & 63) != 56) feed(c, &x, 1, block); uint8_t l[8]; put(l, bits >> 32); put(l + 4, (uint32_t)bits); feed(c, l, 8, block); }
static void block256(mbedtls_sha256_context *c) {
  uint32_t w[64], v[8]; for (int i = 0; i < 16; i++) w[i] = be(c->b + 4 * i);
  for (int i = 16; i < 64; i++) w[i] = w[i - 16] + w[i - 7] + (ror(w[i - 15], 7) ^ ror(w[i - 15], 18) ^ w[i - 15] >> 3) + (ror(w[i - 2], 17) ^ ror(w[i - 2], 19) ^ w[i - 2] >> 10);
  memcpy(v, c->h, 32);
  for (int i = 0; i < 64; i++) { uint32_t e = v[4], a = v[0], t = v[7] + (ror(e, 6) ^ ror(e, 11) ^ ror(e, 25)) + ((e & v[5]) ^ (~e & v[6])) + K[i] + w[i], u = (ror(a, 2) ^ ror(a, 13) ^ ror(a, 22)) + ((a & v[1]) ^ (a & v[2]) ^ (v[1] & v[2])); for (int k = 7; k; k--) v[k] = v[k - 1]; v[4] += t; v[0] = t + u; }
  for (int i = 0; i < 8; i++) c->h[i] += v[i];
}
void mbedtls_sha256_init(mbedtls_sha256_context *c) { memset(c, 0, sizeof *c); } void mbedtls_sha256_free(mbedtls_sha256_context *) {}
int mbedtls_sha256_starts(mbedtls_sha256_context *c, int is224) { static const uint32_t S[8] = {0xc1059ed8, 0x367cd507, 0x3070dd17, 0xf70e5939, 0xffc00b31, 0x68581511, 0x64f98fa7, 0xbefa4fa4}; memcpy(c->h, is224 ? S : H0, 32); c->n = 0; c->is224 = is224; return 0; }
int mbedtls_sha256_update(mbedtls_sha256_context *c, const unsigned char *d, size_t n) { feed(c, d, n, block256); return 0; }
int mbedtls_sha256_finish(mbedtls_sha256_context *c, unsigned char *o) { pad(c, block256); for (int i = 0; i < (c->is224 ? 7 : 8); i++) put(o + 4 * i, c->h[i]); return 0; }
int mbedtls_sha256(const unsigned char *d, size_t n, unsigned char *o, int k) { mbedtls_sha256_context c; mbedtls_sha256_starts(&c, k); mbedtls_sha256_update(&c, d, n); return mbedtls_sha256_finish(&c, o); }
static void block1(mbedtls_sha1_context *c) {
  uint32_t w[80], a = c->h[0], b = c->h[1], d = c->h[2], e = c->h[3], f = c->h[4]; for (int i = 0; i < 80; i++) w[i] = i < 16 ? be(c->b + 4 * i) : ror(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 31);
  for (int i = 0; i < 80; i++) { uint32_t g = i < 20 ? (b & d) | (~b & e) : i < 40 || i >= 60 ? b ^ d ^ e : (b & d) | (b & e) | (d & e), k = i < 20 ? 0x5a827999 : i < 40 ? 0x6ed9eba1 : i < 60 ? 0x8f1bbcdc : 0xca62c1d6, t = ror(a, 27) + g + f + k + w[i]; f = e; e = d; d = ror(b, 2); b = a; a = t; }
  c->h[0] += a; c->h[1] += b; c->h[2] += d; c->h[3] += e; c->h[4] += f;
}
void mbedtls_sha1_init(mbedtls_sha1_context *c) { memset(c, 0, sizeof *c); } void mbedtls_sha1_free(mbedtls_sha1_context *) {}
int mbedtls_sha1_starts(mbedtls_sha1_context *c) { static const uint32_t S[5] = {0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476, 0xc3d2e1f0}; memcpy(c->h, S, 20); c->n = 0; return 0; }
int mbedtls_sha1_update(mbedtls_sha1_context *c, const unsigned char *d, size_t n) { feed(c, d, n, block1); return 0; }
int mbedtls_sha1_finish(mbedtls_sha1_context *c, unsigned char *o) { pad(c, block1); for (int i = 0; i < 5; i++) put(o + 4 * i, c->h[i]); return 0; }
int mbedtls_sha1(const unsigned char *d, size_t n, unsigned char *o) { mbedtls_sha1_context c; mbedtls_sha1_starts(&c); mbedtls_sha1_update(&c, d, n); return mbedtls_sha1_finish(&c, o); }

static uint8_t S_[256], I_[256];
static uint8_t mul(uint8_t a, uint8_t b) { uint8_t r = 0; for (; b; b >>= 1) { if (b & 1) r ^= a; a = a << 1 ^ (a & 0x80 ? 0x1b : 0); } return r; }
static bool boxes = [] { for (int i = 0; i < 256; i++) { uint8_t v = 0; if (i) for (int j = 1; j < 256; j++) if (mul(i, j) == 1) { v = j; break; } uint8_t s = v; for (int k = 1; k < 5; k++) s ^= uint8_t(v << k | v >> (8 - k)); S_[i] = s ^ 0x63; I_[S_[i]] = i; } return true; }();
void mbedtls_aes_init(mbedtls_aes_context *c) { memset(c, 0, sizeof *c); } void mbedtls_aes_free(mbedtls_aes_context *c) { if (c) memset(c, 0, sizeof *c); }
int mbedtls_aes_setkey_enc(mbedtls_aes_context *c, const unsigned char *key, unsigned bits) {
  if (bits != 128 && bits != 192 && bits != 256) return MBEDTLS_ERR_AES_INVALID_KEY_LENGTH;
  int nk = bits / 32; c->rounds = nk + 6; memcpy(c->rk, key, bits / 8); uint8_t rc = 1;
  for (int i = nk; i < 4 * (c->rounds + 1); i++) { uint8_t t[4]; memcpy(t, c->rk + 4 * i - 4, 4); if (i % nk == 0) { uint8_t x = t[0]; t[0] = S_[t[1]] ^ rc; t[1] = S_[t[2]]; t[2] = S_[t[3]]; t[3] = S_[x]; rc = mul(rc, 2); } else if (nk > 6 && i % nk == 4) for (auto &x : t) x = S_[x]; for (int k = 0; k < 4; k++) c->rk[4 * i + k] = c->rk[4 * (i - nk) + k] ^ t[k]; }
  return 0;
}
int mbedtls_aes_setkey_dec(mbedtls_aes_context *c, const unsigned char *k, unsigned b) { return mbedtls_aes_setkey_enc(c, k, b); }
int mbedtls_aes_crypt_ecb(mbedtls_aes_context *c, int mode, const unsigned char in[16], unsigned char out[16]) {
  uint8_t s[16], t[16]; auto key = [&](int r) { for (int i = 0; i < 16; i++) s[i] ^= c->rk[16 * r + i]; }; memcpy(s, in, 16);
  auto mix = [&](int a, int b, int d, int e) { for (int k = 0; k < 16; k += 4) { uint8_t q[4]; memcpy(q, s + k, 4); for (int i = 0; i < 4; i++) s[k + i] = mul(q[i], a) ^ mul(q[(i + 1) & 3], b) ^ mul(q[(i + 2) & 3], d) ^ mul(q[(i + 3) & 3], e); } };
  if (mode == MBEDTLS_AES_ENCRYPT) { key(0); for (int r = 1; r <= c->rounds; r++) { for (int i = 0; i < 16; i++) t[i] = S_[s[(i + 4 * (i & 3)) & 15]]; memcpy(s, t, 16); if (r < c->rounds) mix(2, 3, 1, 1); key(r); } }
  else { key(c->rounds); for (int r = c->rounds - 1; r >= 0; r--) { for (int i = 0; i < 16; i++) t[(i + 4 * (i & 3)) & 15] = I_[s[i]]; memcpy(s, t, 16); key(r); if (r) mix(14, 11, 13, 9); } }
  memcpy(out, s, 16); return 0;
}
int mbedtls_aes_crypt_cbc(mbedtls_aes_context *c, int mode, size_t n, unsigned char iv[16], const unsigned char *in, unsigned char *out) {
  if (n % 16) return MBEDTLS_ERR_AES_INVALID_INPUT_LENGTH;
  for (; n; n -= 16, in += 16, out += 16) { uint8_t k[16]; memcpy(k, in, 16); if (mode == MBEDTLS_AES_ENCRYPT) { for (int i = 0; i < 16; i++) iv[i] ^= k[i]; mbedtls_aes_crypt_ecb(c, mode, iv, out); memcpy(iv, out, 16); } else { mbedtls_aes_crypt_ecb(c, mode, k, out); for (int i = 0; i < 16; i++) out[i] ^= iv[i]; memcpy(iv, k, 16); } }
  return 0;
}
