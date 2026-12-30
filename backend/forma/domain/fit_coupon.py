"""Calibration coupon ("Provino tolleranze"): the real connectors of a kit at a few
clearances side by side, so the user prints it once and picks the fits that work."""
from typing import Literal
from pydantic import Field, field_validator
from .models import Model
from .fits import Fits, FitKind
from .track import TrackFamily

CouponKit = Literal['general', 'track', 'castle']


class FitCouponSettings(Model):
    kind: Literal['fit_coupon'] = 'fit_coupon'
    kit: CouponKit = 'general'
    family: TrackFamily = 'train'                          # kit 'track': whose joints / supports / axles
    connectors: list[FitKind] | None = Field(default=None, max_length=6)   # None = every row of the kit
    steps: list[float] = Field(default_factory=lambda: [-.1, -.05, 0., .05, .1], min_length=2, max_length=7)
    fits: Fits | None = None                               # centre of the steps (None = preset Normale)
    bed: float = Field(default=180, ge=120, le=500)        # the coupon must fit this bed (mm)
    layout: Literal['print', 'assembly'] = 'print'
    replace_group: str | None = Field(default=None, max_length=100)

    @field_validator('steps')
    @classmethod
    def _steps(cls, v):
        if any(abs(x) > .4 for x in v):
            raise ValueError('Passi del provino tra −0,4 e +0,4 mm')
        return sorted(v)
