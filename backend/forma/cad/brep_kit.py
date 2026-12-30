"""Shared exact B-rep kit (no polygonal approximations) for recipe-driven generators.

Single import point for track and castle generators. Implementation lives in
``forma.cad.track.builder``; parts are scene objects of type ``track_part``
regenerated from their recipe by ``forma.cad.track.store``.
"""
from .track.builder import (  # noqa: F401
    Body, Profile2D, Outline, circle, polygon, rounded_rect, rounded_polygon, mirror_u,
    as_profile, place, print_layout, EPS,
)
from .track.store import finalize, remember  # noqa: F401
