"""Robots around real parts: arms, turntables, walkers and drone frames.

Units in mm and degrees, Z up. Every printed part takes its seats from the measures of the
bought parts; a measure written here replaces the one of the catalogue (docs/ROBOT_KIT.md).
"""
from typing import Annotated, Literal
from pydantic import Field, model_validator
from .models import Model

RobotModel = Literal['arm', 'turntable', 'walker', 'drone']
Measure = Annotated[float, Field(ge=0, le=400)]
Angle = Annotated[float, Field(ge=-90, le=90)]


class RealPart(Model):
    """A bought part of the catalogue, with the measures the user took on their own."""
    model: str = Field(max_length=40)
    measures: dict[Annotated[str, Field(max_length=30)], Measure] = Field(default_factory=dict, max_length=30)


class ArmOptions(Model):
    upper: float = Field(default=80, ge=0, le=300)              # joint to joint; raised when the servos need more
    forearm: float = Field(default=70, ge=0, le=300)
    hand: float = Field(default=50, ge=0, le=200)
    finger: float = Field(default=60, ge=20, le=200)            # from the axis of the gripper servo
    payload: float = Field(default=30, ge=0, le=2000)           # g, only for the torque check
    pose: list[Angle] = Field(default_factory=lambda: [0., 25., -70., -30., 20.], min_length=5, max_length=5)   # base, shoulder, elbow, wrist, gripper


class TurntableOptions(Model):
    diameter: float = Field(default=0, ge=0, le=300)            # 0 = as small as the motor allows
    ball: float = Field(default=6, ge=3, le=12)                 # steel balls of the bearing race
    thickness: float = Field(default=6, ge=4, le=20)
    holes: int = Field(default=4, ge=0, le=12)                  # M3 holes on the disc
    angle: Annotated[float, Field(ge=-180, le=180)] = 0


class WalkerOptions(Model):
    legs: Literal[4, 6, 8] = 6
    joints: Literal[2, 3] = 3                                   # servos per leg
    femur: float = Field(default=45, ge=0, le=200)
    tibia: float = Field(default=80, ge=30, le=300)
    swing: float = Field(default=25, ge=5, le=45)               # each side, first joint
    pose: list[Angle] = Field(default_factory=lambda: [0., 10., -90.], min_length=3, max_length=3)


class DroneOptions(Model):
    motors: Literal[4, 6] = 4
    propeller: float = Field(default=0, ge=0, le=400)           # diameter, 0 = usual one for the motor
    arm_thickness: float = Field(default=0, ge=0, le=15)        # 0 = by size
    stack_height: float = Field(default=20, ge=8, le=60)        # room for flight controller and ESC
    legs: float = Field(default=15, ge=0, le=80)
    split_arms: Literal['auto', 'yes', 'no'] = 'auto'


class RobotSettings(Model):
    kind: Literal['robot'] = 'robot'
    replace_group: str | None = Field(default=None, max_length=100)
    model: RobotModel = 'arm'
    parts: dict[Annotated[str, Field(max_length=20)], RealPart] = Field(default_factory=dict, max_length=12)   # by slot; missing = default
    boards: list[RealPart] | None = Field(default=None, max_length=3)      # None = usual ones for the model
    arm: ArmOptions = Field(default_factory=ArmOptions)
    turntable: TurntableOptions = Field(default_factory=TurntableOptions)
    walker: WalkerOptions = Field(default_factory=WalkerOptions)
    drone: DroneOptions = Field(default_factory=DroneOptions)
    clearance: float = Field(default=.25, ge=0, le=1)           # per side, around bought parts
    hole_extra: float = Field(default=.1, ge=0, le=.6)          # on the diameter of small holes: printers make them tight
    wall: float = Field(default=3, ge=2, le=8)
    bed: float = Field(default=220, ge=80, le=1000)             # side of the print bed
    split: bool = True                                          # parts larger than the bed become pieces with dowels
    show_bought: bool = True
    layout: Literal['assembly', 'print', 'coupon'] = 'assembly'      # coupon: small test pieces for the seats

    @model_validator(mode='after')
    def known(self):
        from ..cad.robot.parts import check
        check(self)
        return self
