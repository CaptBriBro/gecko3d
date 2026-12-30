"""Static solid interference report; not a clearance or motion certification."""
from typing import Literal
from pydantic import Field
from .parametric import ParametricModel

class Interference(ParametricModel):
    first: str
    second: str
    first_name: str
    second_name: str
    status: Literal['intersection','possible','clearance']
    volume_mm3: float | None = None
    distance_mm: float | None = None
    message: str

class InterferenceReport(ParametricModel):
    issues: list[Interference] = Field(default_factory=list)
    complete: bool = True
    tested_pairs: int = 0
    skipped: list[str] = Field(default_factory=list)
    minimum_clearance_mm: float=0

class SweepSample(ParametricModel):
    travel: float
    report: InterferenceReport
    error: str | None=None

class SweepReport(ParametricModel):
    samples: list[SweepSample]
    unit: Literal['mm','deg']='mm'
    continuous: Literal[False] = False
    complete: bool
