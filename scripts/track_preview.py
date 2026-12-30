"""Render track commands to shaded PNG previews (developer tool, headless).

Usage (from backend/):
    PYTHONPATH=. .venv/bin/python ../scripts/track_preview.py OUT.png '{"kind":"modular_track","family":"coaster","piece":"curve_90"}' [more JSON commands...]
    PYTHONPATH=. .venv/bin/python ../scripts/track_preview.py OUT.png --family coaster --all-pieces
    PYTHONPATH=. .venv/bin/python ../scripts/track_preview.py OUT.png --family train --vehicles

Each command becomes one tile; several views make a contact sheet.
"""
import json
import math
import sys
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


def _mesh(part):
    import cadquery as cq
    s = part['_shape']
    v, t = s.tessellate(.05, .2)
    v = np.array([p.toTuple() for p in v], float)
    t = np.array(t, int)
    # place
    rz = part['rotation'][2]
    c, si = math.cos(rz), math.sin(rz)
    R = np.array([[c, -si, 0], [si, c, 0], [0, 0, 1]])
    v = v @ R.T + np.array(part['position'])
    return v, t


def _hex(c):
    c = c.lstrip('#')
    if len(c) == 3:
        c = ''.join(ch * 2 for ch in c)
    return np.array([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def render(ax, parts, title):
    light = np.array([.4, -.6, .8])
    light /= np.linalg.norm(light)
    allv, tris, colors = [], [], []
    for p in parts:
        v, t = _mesh(p)
        tri = v[t]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        nn = np.linalg.norm(n, axis=1)
        nn[nn == 0] = 1
        n /= nn[:, None]
        shade = .35 + .65 * np.clip(np.abs(n @ light), 0, 1)
        base = _hex(p.get('color', '#bbbbbb'))
        cols = np.clip(base[None, :] * shade[:, None], 0, 1)
        tris.append(tri)
        colors.append(cols)
        allv.append(v)
    pc = Poly3DCollection(np.vstack(tris), facecolors=np.vstack(colors), edgecolors='none', linewidths=0)
    ax.add_collection3d(pc)
    v = np.vstack(allv)
    lo, hi = v.min(0), v.max(0)
    c = (lo + hi) / 2
    r = (hi - lo).max() / 2 or 1
    ax.set_xlim(c[0] - r, c[0] + r)
    ax.set_ylim(c[1] - r, c[1] + r)
    ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev=28, azim=-58)
    ax.set_axis_off()
    ax.set_title(title, fontsize=8)


def main():
    from forma.cad.track import run_command, catalog
    out = sys.argv[1]
    args = sys.argv[2:]
    commands = []
    if '--family' in args:
        fam = args[args.index('--family') + 1]
        cat = catalog(fam)[0]
        if '--all-pieces' in args:
            step = cat['height_step']
            # descending pieces start high enough to stay above the floor (multiple of the height step)
            commands += [dict(kind='modular_track', family=fam, piece=p['id'], supports=False,
                              elevation=math.ceil(max(0, -p['end'][2]) / step - 1e-9) * step) for p in cat['pieces']]
        if '--vehicles' in args:
            commands += [dict(kind='track_vehicle', family=fam, style=v['id'], modules=2) for v in cat['vehicles'] if v['role'] == 'lead']
        if '--supports' in args:
            commands += [dict(kind='track_support', family=fam, levels=n) for n in (1, 3)]
    commands += [json.loads(a) for a in args if a.startswith('{')]
    n = len(commands)
    cols = min(4, n) or 1
    rows = math.ceil(n / cols)
    fig = plt.figure(figsize=(4 * cols, 4 * rows), dpi=110)
    for i, cmd in enumerate(commands):
        ax = fig.add_subplot(rows, cols, i + 1, projection='3d')
        t = time.time()
        try:
            parts, _ = run_command(cmd)
            render(ax, parts, f"{cmd.get('piece') or cmd.get('style') or cmd['kind']} ({time.time() - t:.1f}s)")
        except Exception as e:  # show the failure in the sheet
            ax.set_axis_off()
            ax.set_title(f"{cmd.get('piece') or cmd.get('style')}: ERRORE\n{str(e)[:80]}", fontsize=7, color='red')
    fig.tight_layout()
    fig.savefig(out)
    print('saved', out)


if __name__ == '__main__':
    main()
