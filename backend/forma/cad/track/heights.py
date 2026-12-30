"""Height editing of a planned layout: raise / lower joints by whole height steps.

The plan (x, y, yaw of every joint) never changes: only the rise of the pieces next to
the edited joints. A piece takes a new rise through its ``path`` override (the catalogue
piece is kept, so options such as the coaster lift chain survive); when the new rise equals
the catalogue one the override is dropped again. Ramps that are no longer needed become
level (``rise = 0``).

Limits come from the family catalogue itself (no family edits needed):
    max grade      steepest average slope of a catalogue ramp (+10 %); family attribute
                   ``max_grade`` overrides it
    rising curves  allowed if the catalogue has a curve that rises (helix, curve lift);
                   family attribute ``rising_curves`` overrides it
    loops          never change their rise
"""
import math

from ...domain.track import TrackPath, TrackLayoutItem


def _catalogue_path(fam, item):
    return TrackPath.model_validate(fam.piece(item.piece).path)


def _current_path(fam, item):
    return item.path or _catalogue_path(fam, item)


def max_grade(fam) -> float:
    v = getattr(fam, 'max_grade', None)
    if v:
        return float(v)
    from .path import plan_length
    best = 0.
    for p in fam.pieces():
        path = TrackPath.model_validate(p.path)
        if path.rise and not path.loop:
            best = max(best, abs(path.rise) / plan_length(path))
    return 1.1 * best if best else .25


def rising_curves(fam) -> bool:
    v = getattr(fam, 'rising_curves', None)
    if v is not None:
        return bool(v)
    for p in fam.pieces():
        path = TrackPath.model_validate(p.path)
        if path.turn and path.rise:
            return True
    return False


def joint_heights(fam, items, elevation=0.):
    """z of every joint (n + 1 values: start of each piece, then the end of the last)."""
    z = [float(elevation)]
    for it in items:
        z.append(z[-1] + _current_path(fam, it).rise)
    return z


def _ramp_hint(fam, rise):
    for p in fam.pieces():
        path = TrackPath.model_validate(p.path)
        if not path.turn and not path.loop and abs(path.rise - rise) < 1e-6:
            return p.label
    return None


def _with_rise(fam, k, item, rise):
    """Item with ``rise`` (same piece); raises a clear Italian error when it cannot rise so."""
    from .path import plan_length
    cur = _current_path(fam, item)
    if abs(cur.rise - rise) < 1e-6:
        return item
    piece = fam.piece(item.piece)
    cat = _catalogue_path(fam, item)
    if cur.loop:
        raise ValueError(f'Il pezzo {k + 1} («{piece.label}») è un giro della morte: non può cambiare quota. '
                         'Sposta la modifica su un giunto vicino.')
    hint = _ramp_hint(fam, rise)
    tip = f' Aggiungi «{hint}» prima o dopo, oppure' if hint else ' Aggiungi una salita/discesa del catalogo, oppure'
    if cur.turn and abs(rise) > 1e-6 and not rising_curves(fam):
        raise ValueError(f'Il pezzo {k + 1} («{piece.label}») è una curva e questa famiglia non ha curve in salita.'
                         f'{tip} modifica un giunto lungo un rettilineo.')
    grade = abs(rise) / max(plan_length(cur), 1e-6)
    if grade > max_grade(fam) + 1e-9:
        raise ValueError(f'Il pezzo {k + 1} («{piece.label}», {plan_length(cur):.0f} mm) non può salire di {abs(rise):.0f} mm: '
                         f'pendenza {grade * 100:.0f}% oltre il massimo {max_grade(fam) * 100:.0f}%.{tip} usa un pezzo più lungo.')
    data = cur.model_dump()
    data['rise'] = float(rise)
    if abs(cat.rise) < 1e-6 and abs(rise) > 1e-6:
        data['ease'] = min(data.get('ease', .5), .35) if not cur.turn else data.get('ease', .5)
    if abs(rise - cat.rise) < 1e-6:
        data['ease'] = cat.ease
    new = TrackPath.model_validate(data)
    if new == cat:
        new = None
    return TrackLayoutItem(piece=item.piece, path=new, options=dict(item.options))


def apply_heights(fam, items, elevation, targets, closed=None, base=0.):
    """New (items, elevation) with joint heights ``targets`` (n + 1 values, mm).

    Every target must be a multiple of the family height step above the floor and not below
    the common plinth ``base``. For a closed circuit the last joint is the first one."""
    from . import plan_layout
    step = fam.height_step
    n = len(items)
    if len(targets) != n + 1:
        raise ValueError(f'Servono {n + 1} quote di giunto, ricevute {len(targets)}')
    if closed is None:
        closed = plan_layout(fam, items, elevation)['closed']
    t = [float(v) for v in targets]
    if closed:
        t[-1] = t[0]
    for j, v in enumerate(t):
        if v < base - 1e-6 or v < -1e-6:
            raise ValueError(f'Il giunto {j + 1} scenderebbe a {v:g} mm, sotto '
                             f'{"la soglia comune" if base else "il pavimento"}: alza prima il resto del circuito.')
        if abs(v / step - round(v / step)) > 1e-6:
            raise ValueError(f'Quota {v:g} mm del giunto {j + 1} non multipla del passo ({step:g} mm)')
    out = [_with_rise(fam, k, it, t[k + 1] - t[k]) for k, it in enumerate(items)]
    plan = plan_layout(fam, out, t[0])
    low = min(min(q[2] for q in p['points']) for p in plan['pieces'])
    if low < min(0., base) - 1e-6 or (base and low < base - 1e-6):
        raise ValueError(f'Con queste quote un pezzo scende a {low:.0f} mm, sotto il pavimento o la soglia: alza i giunti vicini.')
    from .examples import check_example
    ex = dict(items=[i.model_dump(mode='json') for i in out], elevation=t[0], closed=closed)
    for issue in check_example(fam, ex)['issues']:
        if issue.startswith('incrocio') or 'poggia su un tratto' in issue:
            raise ValueError(f'Con queste quote il circuito non funziona: {issue}. '
                             'Dove la pista passa sopra sé stessa serve dislivello: lascia più alto il tratto superiore.')
    return out, t[0], plan


def edit_heights(fam, items, elevation=0., joints=None, delta=0, level=None, base=0.):
    """Raise / lower the selected joints (``None`` = all) by ``delta`` steps, or set them to
    ``level`` mm (snapped to the step). Returns dict(items, elevation, plan, heights, notes)."""
    from . import plan_layout
    step = fam.height_step
    z = joint_heights(fam, items, elevation)
    n = len(items)
    closed = plan_layout(fam, items, elevation)['closed']
    sel = set(range(n + 1)) if joints is None else {int(j) for j in joints}
    if closed:
        if 0 in sel or n in sel:
            sel |= {0, n}
    bad = [j for j in sel if not 0 <= j <= n]
    if bad:
        raise ValueError(f'Giunto {bad[0] + 1} inesistente (il circuito ha {n + 1} giunti)')
    notes = []
    if level is not None:
        snapped = round(float(level) / step) * step
        if abs(snapped - level) > 1e-6:
            notes.append(f'Quota {level:g} mm arrotondata a {snapped:g} mm (multiplo del passo {step:g} mm).')
        target = [snapped if j in sel else v for j, v in enumerate(z)]
    else:
        target = [v + delta * step if j in sel else v for j, v in enumerate(z)]
    out, elev, plan = apply_heights(fam, items, elevation, target, closed, base)
    flat = sum(1 for a, b in zip(items, out) if abs(_current_path(fam, a).rise) > 1e-6 and abs(_current_path(fam, b).rise) < 1e-6)
    ramps = sum(1 for a, b in zip(items, out) if abs(_current_path(fam, a).rise) < 1e-6 and abs(_current_path(fam, b).rise) > 1e-6)
    if flat:
        notes.append(f'{flat} rampe non più necessarie rese in piano.')
    if ramps:
        notes.append(f'{ramps} pezzi ora in pendenza: i sostegni intermedi li seguono.')
    return dict(items=[i.model_dump(mode='json') for i in out], elevation=elev, plan=plan,
                heights=joint_heights(fam, out, elev), closed=closed, notes=notes)
