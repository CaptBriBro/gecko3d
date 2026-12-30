"""Requests of the vehicle run simulator ("Simula marcia") and of the fit check.

Speeds in mm/s, lengths in mm, angles in degrees. The layout part mirrors
``TrackLayoutSettings`` (same items, elevation, joints and supports) so the
simulated track is exactly the one the builder generates.
"""
from pydantic import Field
from .models import Model
from .track import TrackFamily, TrackLayoutItem, TrackPath, ConnectorStyle, OptionValue


class TrackTrainSpec(Model):
    """The train: lead vehicle + trailing modules (as ``TrackVehicleSettings``)."""
    style: str = Field(default='auto', max_length=40)
    modules: int = Field(default=2, ge=0, le=8)
    module_style: str = Field(default='auto', max_length=40)
    options: dict[str, OptionValue] = Field(default_factory=dict)


class TrackSimRequest(Model):
    family: TrackFamily
    items: list[TrackLayoutItem] = Field(min_length=1, max_length=40)
    elevation: float = Field(default=0, ge=0, le=800)
    connector: ConnectorStyle = 'auto'
    clearance: float = Field(default=.25, ge=.05, le=1)
    ties: bool = True
    supports: bool = True
    train: TrackTrainSpec = Field(default_factory=TrackTrainSpec)
    speed: float | None = Field(default=None, ge=10, le=5000)       # powered families; None = family default
    launch_speed: float | None = Field(default=None, ge=0, le=5000)  # gravity families, start / station
    friction: float | None = Field(default=None, ge=0, le=.5)        # None = family default
    collisions: bool = True                                          # test the real track shapes
    max_steps: int = Field(default=600, ge=20, le=2000)              # animation frames returned


class TrackFitRequest(Model):
    """Fit check of one vehicle (optionally with modules) on one piece."""
    family: TrackFamily
    piece: str = Field(min_length=1, max_length=60)
    path: TrackPath | None = None
    options: dict[str, OptionValue] = Field(default_factory=dict)
    connector: ConnectorStyle = 'auto'
    clearance: float = Field(default=.25, ge=.05, le=1)
    ties: bool = True
    train: TrackTrainSpec = Field(default_factory=lambda: TrackTrainSpec(modules=0))
    stations: int = Field(default=5, ge=1, le=9)
    exact: bool = True                                               # B-rep boolean volume where points touch
