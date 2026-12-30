"""DC operating point of the drawn netlist (nodal analysis, piecewise linear parts).

Elements (nodes are net names, ``None`` is never passed):
    ('R', a, b, ohm)                    resistor
    ('V', a, b, volt, ohm)              source with series resistance, a = plus
    ('D', a, k, v0, rd)                 diode: conducts above v0 with slope rd
    ('S', a, b, g, s, vth, ron)         switch closed when V(g) - V(s) > vth
Currents are positive from the first node to the second (for 'V': out of the plus pole)."""
from __future__ import annotations

import numpy as np

GMIN = 1e-9          # every node leaks a little to ground: floating nets stay solvable
OFF = 1e-9


class Solution:
    __slots__ = ('v', 'i')

    def __init__(self, v, i):
        self.v, self.i = v, i        # node -> volt, element key -> ampere


def solve(elements: dict, ground: str) -> Solution:
    """``elements``: key -> element. Always returns: an unstable circuit gives its last iteration."""
    names = {}
    for e in elements.values():
        for n in e[1:5] if e[0] == 'S' else e[1:3]:
            if n != ground and n not in names:
                names[n] = len(names)
    N = len(names)
    keys = list(elements)
    on = {k: False for k in keys if elements[k][0] in 'DS'}
    x = np.zeros(N + 1)               # last slot = ground

    def ix(n):
        return N if n == ground else names[n]
    best = None
    for turn in range(60):
        A, z = np.zeros((N + 1, N + 1)), np.zeros(N + 1)
        A[np.arange(N), np.arange(N)] = GMIN
        for k in keys:
            e = elements[k]
            a, b = ix(e[1]), ix(e[2])
            g, j = 0., 0.
            if e[0] == 'R':
                g = 1 / max(e[3], 1e-3)
            elif e[0] == 'V':
                g = 1 / max(e[4], 1e-3)
                j = e[3] * g
            elif e[0] == 'D':
                g = 1 / e[4] if on[k] else OFF
                j = e[3] * g if on[k] else 0.
            else:
                g = 1 / max(e[6], 1e-3) if on[k] else OFF
            A[a, a] += g
            A[b, b] += g
            A[a, b] -= g
            A[b, a] -= g
            z[a] += j
            z[b] -= j
        x = np.zeros(N + 1)
        if N:
            x[:N] = np.linalg.solve(A[:N, :N], z[:N])
        wrong = []
        for k in on:
            e = elements[k]
            if e[0] == 'D':
                over = x[ix(e[1])] - x[ix(e[2])] - e[3]
            else:
                over = x[ix(e[3])] - x[ix(e[4])] - e[5]
            if (over > 1e-9) != on[k] and abs(over) > 1e-9:
                wrong.append((abs(over), k))
        if not wrong:
            break
        if best is None or len(wrong) < best:
            best = len(wrong)
        for _, k in (wrong if turn < 12 else [max(wrong)]):
            on[k] = not on[k]
    volts = {n: float(x[i]) for n, i in names.items()}
    volts[ground] = 0.
    amps = {}
    for k in keys:
        e = elements[k]
        d = volts[e[1]] - volts[e[2]]
        if e[0] == 'R':
            amps[k] = d / max(e[3], 1e-3)
        elif e[0] == 'V':
            amps[k] = (e[3] - d) / max(e[4], 1e-3)
        elif e[0] == 'D':
            amps[k] = max(0., (d - e[3]) / e[4]) if on[k] else 0.
        else:
            amps[k] = d / max(e[6], 1e-3) if on[k] else 0.
    return Solution(volts, amps)
