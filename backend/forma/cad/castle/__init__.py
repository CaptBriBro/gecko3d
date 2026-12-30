"""Printable castle kit: stone bricks + structure generators (exact B-rep).

Modules (each owned by one area):
    bricks.py      brick catalogue + stone surface helpers   -> BRICKS, build_bricks(settings)
    structures.py  walls, towers, keep, gatehouse, drawbridge… -> STRUCTURES, build_structure(settings)
    relief.py      raised stones: loose stones, inserts, arch rings, separate colours (2D cells in cells.py)
    plaster.py     fallen plaster patches
    landscape.py   garden wall, wall with arch, rocky cliff, ruined tops
    services.py    interiors + utilities primitives (cables, LEDs, water, electronics bays)
    decor.py       decor + habitat pieces (ids 'decor_*', 'habitat_*'): lanterns, banners, doors, balconies, tubes, tunnels…
    moat.py        watertight moat segments + plumbing (structure ids 'moat_*') -> MOAT, build_moat(settings)
    layouts.py     whole-castle presets                       -> PRESETS, build_layout(settings)
    styles.py      castle styles (look only: masonry, roofs, crenels, arches, colours) -> CASTLE_STYLES, resolve_style
Geometry uses ``forma.cad.brep_kit`` (shared with the track system).
"""
from ...domain.castle import CastleBrickSettings, CastleStructureSettings, CastleLayoutSettings

SETTINGS = {
    'castle_brick': CastleBrickSettings,
    'castle_structure': CastleStructureSettings,
    'castle_layout': CastleLayoutSettings,
}


def _model_from_payload(payload):
    """Rebuild a command from ``shape_cache.command_payload`` keeping its explicitly-set fields."""
    full, given = payload['full'], payload['set']
    model = SETTINGS[full['kind']]
    m = model.model_validate(given)
    if m.model_dump(mode='json', exclude={'replace_group'}) != full:
        m = model.model_validate(full)
        m.__pydantic_fields_set__ = set(given)
    return m


def structure_task(payload):
    """Worker / cache task: one castle structure (wall, tower, decor, moat…)."""
    return _run_now(_model_from_payload(payload))


def run_command(command):
    """Parts with live ``_shape`` for a castle command (model or dict).

    Structures are cached (memory + disk, see ``forma.cad.shape_cache``); whole castles build
    their distinct structures on the shared worker pool (``forma.cad.parallel``)."""
    if isinstance(command, dict):
        command = SETTINGS[command['kind']].model_validate(command)
    from .styles import resolve_style
    command = resolve_style(command)   # castle style: fills only the look fields the user did not set
    if command.kind == 'castle_structure':
        from .. import shape_cache
        # same cache key as the parallel prefetch ('task:' + structure_task), built in-process
        # from the original model (no re-validation)
        return shape_cache.cached('task:forma.cad.castle:structure_task', shape_cache.command_payload(command),
                                  lambda: _run_now(command))
    return _run_now(command)  # castle_layout: layouts.build_layout uses the shared parallel pool


def _run_now(command):
    try:
        if command.kind == 'castle_brick':
            from .bricks import build_bricks
            return build_bricks(command)
        if command.kind == 'castle_structure' and command.structure.startswith(('decor_', 'habitat_')):
            from .decor import build_decor
            return build_decor(command)
        if command.kind == 'castle_structure' and command.structure.startswith('moat_'):
            from .moat import build_moat
            return build_moat(command)
        if command.kind == 'castle_structure':
            from .structures import build_structure
            return build_structure(command)
        from .layouts import build_layout
        return build_layout(command)
    except (ImportError, NotImplementedError) as e:
        raise ValueError(f'Generatore castello non ancora disponibile: {e}') from e
    except Exception as e:
        # safety net: a raw OpenCascade failure (Standard_Failure, StdFail_NotDone…) must reach the
        # user as a clear Italian message, never as an internal server error
        if isinstance(e, ValueError) or type(e).__name__ == 'Cancelled' or not _is_occ_error(e):
            raise
        what = getattr(command, 'structure', None) or getattr(command, 'shape', None) or getattr(command, 'preset', None) or ''
        raise ValueError(f'Geometria non costruibile per «{what}» con queste misure (errore del kernel CAD: '
                         f'{type(e).__name__}). Prova misure meno estreme: più altezza, larghezza o raggio.') from e


def _is_occ_error(e):
    mod = type(e).__module__ or ''
    return mod.startswith('OCP') or type(e).__name__.startswith(('Standard_', 'StdFail_', 'BRep', 'Geom'))


def generate(command):
    """Service entry point: parts ready for the scene (recipe attached).

    Progress (forma.cad.progress): structures fill 0–92 % (generators report
    inside that range), then finalize and caching.
    """
    from ..brep_kit import finalize
    from .. import progress
    if isinstance(command, dict):
        command = SETTINGS[command['kind']].model_validate(command)
    parse_bed((command.options or {}).get('bed'))   # a wrong print volume fails before the CAD work
    with progress.span(0, .92, 'Costruzione delle strutture'):
        parts, notes = run_command(command)
    from .styles import recolor
    recolor(parts, getattr(command, 'style', None))
    opts = getattr(command, 'options', None) or {}
    notes = list(notes) + bed_notes(parts, opts.get('bed'), getattr(command, 'build', None) or opts.get('build'))
    if len(parts) > 140:
        raise ValueError(f'Troppe parti per una scena ({len(parts)}, max 140): usa la modalità «monolitica» o a sezioni')
    progress.stage(f'Rifinitura di {len(parts)} pezzi')
    with progress.span(.92, 1, 'Salvataggio in cache'):
        return finalize(command, parts), notes


DEFAULT_BED = (220., 220., 250.)   # same default volume as the «Dividi» tool (SplitSettings)


def parse_bed(value):
    """Print volume from ``options['bed']``: a number (cube edge, mm) or 'XxYxZ' / 'X×Y×Z'."""
    if value in (None, '', 0):
        return DEFAULT_BED
    try:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            dims = [float(value)] * 3
        else:
            dims = [float(t) for t in str(value).lower().replace('×', 'x').replace('*', 'x').split('x')]
            dims = dims * 3 if len(dims) == 1 else dims
        if len(dims) != 3 or min(dims) < 50 or max(dims) > 2000:
            raise ValueError
    except ValueError:
        raise ValueError(f'Piano di stampa «{value}» non valido: usa un numero (mm) o «XxYxZ», es. 256x256x256 '
                         '(da 50 a 2000 mm)') from None
    return tuple(dims)


def bed_notes(parts, bed=None, build=None):
    """Warnings for parts that do not fit the print volume in any axis-aligned orientation."""
    vol = sorted(parse_bed(bed))
    big = []
    for p in parts:
        shp = p.get('_shape')
        if shp is None:
            continue
        bb = shp.BoundingBox()
        dims = sorted((bb.xlen, bb.ylen, bb.zlen))
        if any(d > v + .01 for d, v in zip(dims, vol)):
            big.append((p.get('name') or 'pezzo', bb.xlen, bb.ylen, bb.zlen, dims))
    if not big:
        return []
    names = {}
    for n, x, y, z, _ in big:
        names.setdefault(n, (x, y, z))
    listed = '; '.join(f'«{n}» {x:.0f}×{y:.0f}×{z:.0f} mm' for n, (x, y, z) in list(names.items())[:6])
    more = f' e altri {len(names) - 6}' if len(names) > 6 else ''
    tall_only = all(d[0] <= vol[0] + .01 and d[1] <= vol[1] + .01 for *_, d in big)
    hint = ('usa la costruzione «a sezioni» (build: sections) per dividerli in altezza con perni di centraggio, '
            'oppure options «fit_bed»: true' if tall_only and build != 'sections' else
            'attiva options «fit_bed»: true (con «bed» del tuo piano): i pezzi vengono divisi in altezza con perni '
            'e in pianta in tessere con chiavi a farfalla o spine; in alternativa riduci la scala della muratura')
    what = '1 pezzo non entra' if len(big) == 1 else f'{len(big)} pezzi non entrano'
    return [f'⚠ {what} nel piano di stampa {vol[0]:.0f}×{vol[1]:.0f}×{vol[2]:.0f} mm '
            f'(options «bed» per il tuo): {listed}{more}. Per stamparli: {hint}.']


def catalog():
    """JSON-ready catalogue for the UI (no CAD)."""
    from .. import parallel
    parallel.warm_async()  # the builder UI is opening: start the CAD workers now
    out = dict(bricks=[], structures=[], presets=[], modifiers=[], modifier_presets=[], brick_sets=[], styles=[])
    from importlib import import_module
    for key, mod, name in (('bricks', 'bricks', 'BRICKS'), ('structures', 'structures', 'STRUCTURES'),
                           ('structures', 'moat', 'MOAT'), ('structures', 'decor', 'DECOR'), ('presets', 'layouts', 'PRESETS'), ('modifiers', 'bricks', 'MODIFIERS'), ('modifier_presets', 'bricks', 'MODIFIER_PRESETS'), ('brick_sets', 'bricks', 'BRICK_SETS'), ('styles', 'styles', 'CASTLE_STYLES')):
        try:
            out[key] += [dict(d) for d in getattr(import_module(f'.{mod}', __package__), name)]
        except Exception:
            continue  # module not available yet: keep the rest of the catalogue
    return out
