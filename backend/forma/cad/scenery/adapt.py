"""Tracks and ground of a scene brought together: which recipes change, without making any part.

The answer holds only the pieces whose recipe differs from the one in the scene: asking again
after they are made gives nothing more to do.
"""
from __future__ import annotations

import math

import numpy as np

from .rails import Rails, _turn, follow

ROCKS = ('rocks', 'islet', 'frozen', 'lavarocks')      # themed rocks that are simply dug out around a track


def takes(command):
    return command.element == 'hill' or command.element == 'prop' and command.prop.piece in ROCKS


def _seen_from(ground, at):
    """Place ``at`` in the frame of ``ground``."""
    x, y = _turn(at[0] - ground[0], at[1] - ground[1], -ground[3])
    turn = (at[3] - ground[3] + 180) % 360 - 180
    return round(float(x), 2), round(float(y), 2), round(float(at[2] - ground[2]), 2), round(float(turn), 3)


def _terrain(command, rails):
    from . import _ground
    return _ground(command.model_copy(update=dict(rails=rails, grove=command.grove.model_copy(update=dict(count=0))))).T


def adapt(request):
    """dict(grounds=[{group, command}], tracks=[{group, command}], problems=[...])."""
    from ...domain.scenery import Rail
    grounds = [g for g in request.grounds if takes(g.command)]
    tracks = {t.group: (t.command.model_copy(update=dict(resting=[], replace_group=None)), t.at) for t in request.tracks if t.command.layout == 'assembly'}
    first, problems, out = {k: v[0] for k, v in tracks.items()}, [], []
    followed = [g for g in grounds if g.command.rail.who == 'track' and g.command.element == 'hill']
    if followed and tracks:
        shapes = []
        for g in followed:
            T = _terrain(g.command, [])
            shapes.append(lambda Q, T=T, at=g.at: _height(T, at, Q))
        for k, (t, at) in tracks.items():
            try:
                tracks[k] = follow(t, at, shapes), at
            except ValueError as e:
                problems.append(str(e))
    stays = {k: [] for k in tracks}
    for g in grounds:
        c, rails = g.command, []
        for k, (t, at) in tracks.items():
            if c.rail.who == 'none':
                break
            r = Rail(group=k, track=t, at=_seen_from(g.at, at))
            if _meets(c, r, g.reach):
                rails.append(r)
        if c.element == 'hill' and rails:
            T = None
            try:
                T = _terrain(c, rails)
            except ValueError as e:
                problems.append(str(e))
                rails = list(c.rails)
            if T is not None:
                for r, l in zip(rails, T.rails.lines):
                    stays[r.group] += T.rails.rests(l)
        if g.changed or rails != c.rails:
            out.append(dict(group=g.group, command=c.model_copy(update=dict(rails=rails, replace_group=g.group)).model_dump(mode='json')))
    moved = []
    for t in request.tracks:
        if t.group not in tracks:
            continue
        rest = _join(stays[t.group]) if t.command.supports else []
        new = tracks[t.group][0]
        if new != first[t.group] or rest != [tuple(q) for q in t.command.resting]:
            moved.append(dict(group=t.group, command=new.model_copy(update=dict(resting=rest, replace_group=t.group)).model_dump(mode='json')))
    return dict(grounds=out, tracks=moved, problems=list(dict.fromkeys(problems)))


def _height(T, at, Q):
    x, y = _turn(Q[:, 0] - at[0], Q[:, 1] - at[1], 0)
    a = math.radians(-at[3])
    P = np.column_stack([x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)])
    return T.height(P) + at[2], T.inside(P)


def _meets(c, rail, reach):
    from .rails import Line
    l = Line(rail)
    if c.element == 'hill':
        reach = math.hypot(c.hill.width, c.hill.depth) / 2
        near = np.hypot(*l.P.T) < reach + l.w
        if not near.any():
            return False
        from .terrain import Terrain
        T = Terrain.__new__(Terrain)                     # only the outline
        T.h, T.cave, T.shell, T.a, T.b = c.hill, None, None, c.hill.width / 2, c.hill.depth / 2
        T._outline()
        return bool((T.inside(l.P) > -l.w).any())
    return bool((np.hypot(*l.P.T) < reach + l.w).any())


def _join(stretches):
    out = []
    for a, b in sorted(stretches):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out
