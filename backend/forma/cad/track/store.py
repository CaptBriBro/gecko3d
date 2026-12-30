"""Regenerate ``track_part`` solids from their recipe, with an in-process LRU cache.

A track part stores ``track_recipe = {'command': <full command>, 'index': i}``.
Its exact B-rep is the i-th part produced by the command, in local coordinates
(the object's position / rotation place it in the scene).
"""
import json
import threading
from collections import OrderedDict

_LOCK = threading.Lock()
_CACHE: 'OrderedDict[str, list]' = OrderedDict()
_MAX = 48


def _key(command: dict) -> str:
    return json.dumps(command, sort_keys=True, separators=(',', ':'))


def remember(command: dict, shapes: list):
    with _LOCK:
        k = _key(command)
        _CACHE[k] = shapes
        _CACHE.move_to_end(k)
        while len(_CACHE) > _MAX:
            _CACHE.popitem(last=False)


def _disk_put(command: dict, shapes: list):
    from .. import shape_cache
    shape_cache.disk_put(shape_cache.key_for('recipe', command), [{'_shape': s} for s in shapes])


def _disk_get(command: dict):
    from .. import shape_cache
    hit = shape_cache.disk_get(shape_cache.key_for('recipe', command))
    return None if hit is None else [p['_shape'] for p in hit[0]]


def _regenerate(command: dict, explicit: dict | None = None):
    # rebuild from the explicitly-set fields when known: defaults that depend on whether a
    # field was set (e.g. a castle preset's own size) are then resolved exactly as at first build
    if explicit:
        command = explicit
    kind = command.get('kind', '')
    if kind.startswith('castle_'):
        from ..castle import run_command
    elif kind == 'robot':
        from ..robot import run_command
    elif kind == 'scenery':
        from ..scenery import run_command
    elif kind == 'terrarium':
        from ..terrarium import run_command
    else:
        from . import run_command
    parts, _ = run_command(command)
    return [p['_shape'] for p in parts]


def finalize(command, parts):
    """Attach ``track_recipe`` to generated parts, cache their shapes, drop live shapes.

    ``command`` is the pydantic command; its JSON dump (without replace_group) is
    the recipe, identical to ``mechanical_recipe``.
    """
    dump = command.model_dump(mode='json', exclude={'replace_group'})
    shapes = [p['_shape'] for p in parts]
    remember(dump, shapes)
    _disk_put(dump, shapes)
    explicit = command.model_dump(mode='json', exclude_unset=True, exclude={'replace_group'})
    explicit['kind'] = dump.get('kind')
    for i, p in enumerate(parts):
        p['track_recipe'] = {'command': dump, 'index': i, 'explicit': explicit}
        del p['_shape']
    return parts


def shape_for(recipe: dict):
    command, index = recipe['command'], recipe['index']
    k = _key(command)
    with _LOCK:
        shapes = _CACHE.get(k)
        if shapes is not None:
            _CACHE.move_to_end(k)
    if shapes is None:
        # after a restart: the exact shapes saved at generation time (binary BRep), else rebuild
        shapes = _disk_get(command)
        if shapes is None:
            shapes = _regenerate(command, recipe.get('explicit'))
            _disk_put(command, shapes)
        remember(command, shapes)
    if not 0 <= index < len(shapes):
        raise ValueError('Ricetta pezzo pista non più valida: rigenera il gruppo')
    return shapes[index]
