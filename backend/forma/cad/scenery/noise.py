"""Repeatable smooth noise (numpy only): the same seed gives the same shape on every machine."""
from __future__ import annotations

import zlib

import numpy as np


def rng(seed, *tag):
    """Generator of one named choice: adding a choice never shifts the others."""
    return np.random.Generator(np.random.PCG64([int(seed) & 0xffffffff, zlib.crc32(repr(tag).encode())]))


def _hash(ix, iy, seed):
    with np.errstate(over='ignore'):
        h = (ix.astype(np.int64).astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)
             ^ iy.astype(np.int64).astype(np.uint64) * np.uint64(0xC2B2AE3D27D4EB4F)
             ^ np.uint64((int(seed) * 0x165667B1 + 0x27D4EB2F) & 0xffffffffffffffff))
        h ^= h >> np.uint64(29)
        h *= np.uint64(0xBF58476D1CE4E5B9)
        h ^= h >> np.uint64(32)
        h *= np.uint64(0x94D049BB133111EB)
        h ^= h >> np.uint64(29)
    return (h >> np.uint64(11)).astype(float) / 2. ** 53


def value(x, y, seed):
    """Smooth value noise in [-1, 1], one bump per unit."""
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    a = _hash(ix, iy, seed) * (1 - fx) + _hash(ix + 1, iy, seed) * fx
    b = _hash(ix, iy + 1, seed) * (1 - fx) + _hash(ix + 1, iy + 1, seed) * fx
    return 2 * (a * (1 - fy) + b * fy) - 1


def fbm(x, y, seed, octaves=3, gain=.5):
    out, amp, tot = 0., 1., 0.
    for k in range(octaves):
        # turned a little at every octave: no visible grid
        c, s = np.cos(.6 * k + .3), np.sin(.6 * k + .3)
        out = out + amp * value((x * c - y * s) * 2 ** k + 17.3 * k, (x * s + y * c) * 2 ** k - 9.1 * k, seed + 101 * k)
        tot += amp
        amp *= gain
    return out / tot


def ring(theta, seed, n):
    """Periodic noise in [-1, 1] with about ``n`` bumps around a turn."""
    r = n / (2 * np.pi)
    return value(r * np.cos(theta) + 31.7, r * np.sin(theta) - 12.9, seed)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
