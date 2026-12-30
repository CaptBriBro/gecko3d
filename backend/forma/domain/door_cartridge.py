"""Independent interchangeable door, dimensions in mm; local opening normal +Z."""
from typing import Literal
from .face import CartridgeParameters

class DoorCartridgeSettings(CartridgeParameters):
    kind: Literal['door_cartridge']='door_cartridge'
    layout: Literal['assembly','print','exploded']='assembly'
