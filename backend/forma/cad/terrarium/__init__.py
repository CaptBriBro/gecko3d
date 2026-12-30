"""Modular terrariums: stackable framed components with doors, drawers, lights and sensors.

    geometry.py   boxes, tools and pieces as plain numbers
    materials.py  frame and panel materials
    joints.py     frame joints and drawer corners (registries)
    frame.py      posts, rails, beams          panels.py    windows and doors (registry)
    interior.py   shelves, drawers, bay        equipment.py lights, sensors, boards (registry)
    tub.py        sliding tub and its guides   feet.py      feet and wheels
    ports.py      tube fittings through walls
    modules.py    the components (registry)    stack.py     positions, load paths, pins
    report.py     cut list, front view   drawing.py  workshop drawing of each piece
           solids.py    exact B-rep
Entry points: ``plan`` (instant, no CAD), ``workshop`` (drawings of the pieces), ``generate`` (scene parts), ``catalog``.
"""
from dataclasses import asdict

from ...domain.terrarium import TerrariumSettings, TerrariumModule, FrameSettings, StackJoint, SideSettings, Shelf, Tub, HORIZONTAL_FILLS, MAX_MODULES

MAX_PARTS = 300


def _settings(command):
    return TerrariumSettings.model_validate(command) if isinstance(command, dict) else command


def _planned(command):
    from .report import Report
    from .stack import Stack
    report = Report(command, Stack(command).build())
    if len(report.pieces) > MAX_PARTS:
        raise ValueError(f'Troppi pezzi per una scena ({len(report.pieces)}, massimo {MAX_PARTS}): dividi il terrario in due gruppi o riduci i cassetti.')
    return report


def plan(command):
    """Sizes, cut list, shopping list and front view, without any CAD."""
    return _planned(_settings(command)).as_dict()


def workshop(command):
    """Cut list with the dimensioned drawing of every piece, joints included, without any CAD."""
    return _planned(_settings(command)).workshop()


def run_command(command):
    """Parts with live ``_shape`` and the notes for the user."""
    from .. import progress
    from ..bedcut import divide
    from ..brep_kit import print_layout
    from .solids import PartMaker
    command = _settings(command)
    report, maker = _planned(command), PartMaker()
    parts, cut = [], []
    for i, (placed, piece) in enumerate(report.pieces):
        progress.stage(f'{placed.title}: {piece.name}')
        with progress.span(i / len(report.pieces), (i + 1) / len(report.pieces)):
            made = [maker.make(placed, piece, command.layout)]
            if command.split and piece.material == 'printed':
                made, said = divide(made, command.bed, command.frame.joint.clearance, command.frame.joint.clearance)
                cut += said
            parts += made
    if command.layout == 'print':
        parts = print_layout(parts)
    for p in parts:                       # where the recipe puts it: a moved group is updated in place
        p['recipe_position'] = list(p['position'])
    size = report.size()
    return parts, [f'Ingombro {size["width"]:g} × {size["depth"]:g} × {size["height"]:g} mm, peso stimato a vuoto {report.weight():g} kg.', *report.notes(), *cut]


def generate(command):
    from .. import progress
    from ..brep_kit import finalize
    command = _settings(command)
    with progress.span(0, .92, 'Costruzione del terrario'):
        parts, notes = run_command(command)
    with progress.span(.92, 1, 'Salvataggio in cache'):
        return finalize(command, parts), notes


def catalog():
    """Everything the UI offers, with the defaults declared once in the domain model."""
    from .equipment import CATALOG
    from .joints import DRAWER_JOINTS, FRAME_JOINTS
    from .materials import FRAME_MATERIALS
    from .modules import MODULES
    from .panels import FILLS
    from .presets import PRESETS

    def module(d):
        return TerrariumModule.model_validate(d).model_dump(mode='json')

    return dict(
        materials=[dict(id=m.id, label=m.label, color=m.color, hint=m.hint, joints=list(m.joints), slotted=m.slotted) for m in FRAME_MATERIALS.values()],
        joints=[dict(id=j.id, label=j.label, hint=j.hint, fields=list(j.fields)) for j in FRAME_JOINTS.values()],
        drawer_joints=[dict(id=j.id, label=j.label, hint=j.hint) for j in DRAWER_JOINTS.values()],
        fills=[dict(id=f.id, label=f.label, hint=f.hint, fields=list(f.fields), horizontal=f.id in HORIZONTAL_FILLS) for f in FILLS.values()],
        devices=[{k: v for k, v in asdict(d).items() if k not in ('blocks', 'cable')} for d in CATALOG.values()],
        modules=[dict(id=k, label=m.label, hint=m.hint, features=list(m.features), rails=list(m.rails),
                      defaults=module(dict(id='new', kind=k, **m.defaults))) for k, m in MODULES.items()],
        presets=[dict(id=p['id'], label=p['label'], hint=p['hint'], modules=[module(m) for m in p['modules']]) for p in PRESETS],
        defaults=dict(frame=FrameSettings().model_dump(mode='json'), stack=StackJoint().model_dump(mode='json'),
                      side=SideSettings().model_dump(mode='json'), shelf=Shelf().model_dump(mode='json'), tub=Tub().model_dump(mode='json')),
        limits=dict(modules=MAX_MODULES, parts=MAX_PARTS))
