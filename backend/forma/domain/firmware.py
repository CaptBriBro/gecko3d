"""ESP32 firmware of a project and its simulation: what is saved and what travels over HTTP.

Saved with the project (``Project.firmware``): the sketch, the values of the simulated parts, where
each part sits in the 3D scene and the starting environment. The wiring is NOT here: it is the
project's own netlist (``instances`` and ``nets``), the single source of truth."""
from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, field_validator, model_validator
from sqlmodel import SQLModel

Value = bool | float | str
FILE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_-]{0,60}\.(ino|h|hpp|cpp|c)')


class Strict(SQLModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class SourceFile(Strict):
    name: str = Field(max_length=70)
    content: str = Field(default='', max_length=200_000)

    @field_validator('name')
    @classmethod
    def plain(cls, v):
        if not FILE.fullmatch(v):
            raise ValueError('Nome del file non valido: lettere, numeri, - e _ con estensione .ino, .h, .hpp, .cpp o .c')
        return v


class DevicePose(Strict):
    """Where the part is shown in the 3D scene (mm). ``normal`` = way out of the surface it rests on."""
    position: tuple[float, float, float] = (0, 0, 0)
    normal: tuple[float, float, float] = (0, 0, 1)
    spin: float = Field(default=0, ge=-360, le=360)
    object_id: str | None = Field(default=None, max_length=120)      # CAD object that lights up / carries the part

    @model_validator(mode='after')
    def bounded(self):
        if any(abs(v) > 100_000 for v in self.position):
            raise ValueError('Posizione del componente fuori limite')
        if sum(v * v for v in self.normal) < 1e-6:
            raise ValueError('Direzione di appoggio nulla')
        return self


class JointLink(Strict):
    """The joint of a robot in the scene that this motor turns (parts carry it as ``robot_rig``)."""
    group: str = Field(max_length=100)                             # mechanical_group of the robot
    joint: str = Field(max_length=60)
    reverse: bool = False


class DeviceBinding(Strict):
    """Behaviour of one ``Project.instances`` item. ``model`` None = the one of its library component."""
    model: str | None = Field(default=None, max_length=60)
    pins: dict[str, str] = Field(default_factory=dict, max_length=60)      # model pin -> component pin number
    params: dict[str, Value] = Field(default_factory=dict, max_length=40)
    pose: DevicePose | None = None
    drives: JointLink | None = None


class Environment(Strict):
    """Starting conditions around the sensors, with a one-room thermal model."""
    ambient_c: float = Field(default=20, ge=-40, le=80)          # outside, where the heat goes
    temperature_c: float = Field(default=20, ge=-40, le=100)
    humidity: float = Field(default=50, ge=0, le=100)
    light_lux: float = Field(default=200, ge=0, le=100_000)
    volume_l: float = Field(default=60, ge=.5, le=100_000)
    loss_w_per_k: float = Field(default=1.5, ge=.01, le=1000)     # heat lost per degree of difference
    react: bool = True                                           # heaters, lamps and fans change it


class RobotCommand(Strict):
    """One command of a robot: the sketch runs its function ``comando_<action>()``."""
    action: str = Field(pattern=r'^[a-z][a-z0-9_]{0,23}$')
    label: str = Field(min_length=1, max_length=30, pattern=r'^[^<>&"\\\x00-\x1f]+$')
    word: str = Field(default='', max_length=20, pattern=r'^[!#-;=?-\[\]-~]*$')   # typed in the terminal, '' = none
    button: str | None = Field(default=None, max_length=120)      # instance id of a push button; 'new' = add one


class RobotControls(Strict):
    """How a robot is commanded. The program that reads it is written by firmware/commands.py."""
    group: str = Field(max_length=100)
    commands: list[RobotCommand] = Field(min_length=1, max_length=20)
    serial: bool = True
    wifi: Literal['off', 'ap', 'station'] = 'off'                  # network of the robot / the one at home
    hold: bool = True                                             # buttons and page: it walks only while they are held

    @model_validator(mode='after')
    def distinct(self):
        actions, words = [c.action for c in self.commands], [c.word.lower() for c in self.commands if c.word]
        if 'fermo' not in actions:
            raise ValueError('Il comando «Fermo» serve sempre.')
        if len(set(actions)) != len(actions):
            raise ValueError('Due comandi fanno la stessa azione.')
        if len(set(words)) != len(words):
            raise ValueError('Due comandi hanno la stessa parola: cambiane una.')
        return self


class FirmwareProject(Strict):
    board: str | None = Field(default=None, max_length=120)       # instance id of the ESP32
    files: list[SourceFile] = Field(default_factory=list, max_length=20)
    devices: dict[str, DeviceBinding] = Field(default_factory=dict, max_length=100)
    environment: Environment = Field(default_factory=Environment)
    controls: RobotControls | None = None
    fqbn: str | None = Field(default=None, max_length=200, pattern=r'^[a-z0-9_]+:[a-z0-9_]+:[A-Za-z0-9_.-]+(:[A-Za-z0-9_.=,-]+)?$')

    @model_validator(mode='after')
    def names(self):
        if len({f.name.lower() for f in self.files}) != len(self.files):
            raise ValueError('Due file del programma hanno lo stesso nome')
        if sum(len(f.content) for f in self.files) > 600_000:
            raise ValueError('Programma troppo lungo')
        return self


# ---------------------------------------------------------------- HTTP
class Diagnostic(Strict):
    file: str = ''
    line: int = 0
    column: int = 0
    severity: Literal['error', 'warning', 'note'] = 'error'
    message: str


class StepRequest(Strict):
    dt_ms: float = Field(default=100, gt=0, le=60_000)
    inputs: dict[str, dict[str, Value]] = Field(default_factory=dict, max_length=100)
    environment: dict[str, float | bool] = Field(default_factory=dict, max_length=10)
    serial: str = Field(default='', max_length=4000)


class HttpProbe(Strict):
    """A request to the web server written in the sketch."""
    method: Literal['GET', 'POST', 'PUT', 'DELETE'] = 'GET'
    path: str = Field(default='/', max_length=2000, pattern=r'^/')
    body: str = Field(default='', max_length=20_000)
    headers: dict[Annotated[str, Field(pattern=r'^[A-Za-z0-9_-]{1,60}$')], Annotated[str, Field(max_length=500, pattern=r'^[^\r\n]*$')]] = Field(default_factory=dict, max_length=10)
