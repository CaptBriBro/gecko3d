"""Universal end joints between track pieces.

Convention: a standard piece has a FEMALE joint at its start and a MALE joint at
its end, so any piece connects to any other of the same family. Adapter pieces
(male-male, female-female) let the user reverse direction.

All joints are built on a level end frame. ``inward`` is +1 at the start frame
(the piece material lies along +T) and -1 at the end frame (material along -T).
Male features protrude outward (-inward), female cavities go inward.
"""
from dataclasses import dataclass
from .builder import Body, EPS, circle
from .path import Frame


@dataclass(frozen=True)
class JointSpec:
    """Size of the joint, in the deck plane (w along track, u lateral, v up)."""
    style: str = 'puzzle'           # puzzle | dovetail | peg
    u: float = 0.                   # lateral centre of the joint
    v0: float = 0.                  # bottom of the joint (deck underside)
    height: float = 6.              # thickness of the male tongue / depth of socket
    neck: float = 6.                # puzzle neck width / dovetail root width / peg diameter
    knob: float = 11.               # puzzle knob diameter / dovetail tip width
    reach: float = 12.              # how far the male protrudes beyond the end
    pegs: tuple = ()                # peg style: tuple of (u, v) centres on the end face


def _profile(spec: JointSpec, grow: float):
    """Joint outline in deck coordinates (w >= 0 = outward from the end, u lateral)."""
    g = grow
    if spec.style == 'dovetail':
        r, t = spec.neck / 2 + g, spec.knob / 2 + g
        return [(-EPS - 1, -r), (spec.reach + g, -t), (spec.reach + g, t), (-EPS - 1, r)]
    if spec.style == 'puzzle':
        n = spec.neck / 2 + g
        k = spec.knob / 2 + g
        cw = spec.reach - spec.knob / 2  # knob centre
        neck = [(-EPS - 1, -n), (cw, -n), (cw, n), (-EPS - 1, n)]
        return neck, ('circle', cw, k)
    raise ValueError('Stile giunto non supportato: ' + spec.style)


def joint_clearance(spec: JointSpec, clearance: float, fits=None) -> float:
    """Clearance per side of a joint: sliding fit for puzzle/dovetail, press fit for pegs.

    ``fits`` is a ``FitTable``; without it (legacy callers) ``clearance`` is used as is."""
    if fits is None:
        return clearance
    return fits.get('press' if spec.style == 'peg' else 'sliding', legacy=clearance)


def add_joint(body: Body, frame: Frame, spec: JointSpec, role: str, inward: int, clearance: float, label: str, fits=None):
    """Add a male tongue (role='male') or cut a female socket (role='female').

    ``fits`` (FitTable, optional): sliding fit for puzzle/dovetail, press fit for pegs."""
    clearance = joint_clearance(spec, clearance, fits)
    if spec.style == 'peg':
        for i, (pu, pv) in enumerate(spec.pegs):
            if role == 'male':
                origin = frame.at(u=pu, v=pv, w=inward * 1.)
                body.cylinder('add', origin, tuple(-inward * c for c in frame.t), spec.neck, spec.reach + 1, f'{label} perno {i + 1}')
            else:
                origin = frame.at(u=pu, v=pv, w=-inward * EPS)
                body.cylinder('cut', origin, tuple(inward * c for c in frame.t), spec.neck + 2 * clearance, spec.reach + clearance + EPS, f'{label} foro {i + 1}')
        return
    male = role == 'male'
    grow = 0. if male else clearance
    op = 'add' if male else 'cut'
    h = spec.height if male else spec.height + clearance
    v0 = spec.v0 if male else spec.v0 - EPS
    # The female socket is the mating male seen from this piece: same T, same L.
    # Male: outward = -inward * T.  Female: the mating male enters along +inward * T.
    sign = -inward if male else inward
    prof = _profile(spec, grow)
    shapes = prof if spec.style == 'puzzle' else (prof,)
    for i, shape in enumerate(shapes):
        if isinstance(shape, tuple) and shape[0] == 'circle':
            # Deck plane coordinates are (w, u): exact circle centred on the knob.
            pts = circle(shape[2], sign * shape[1], spec.u)
        else:
            pts = [(sign * w, spec.u + u) for w, u in shape]
            if sign < 0:
                pts = list(reversed(pts))  # keep CCW winding after the reflection
        body.deck_prism(op, frame, pts, v0, h, label if len(shapes) == 1 else f"{label} {('collo', 'testa')[i]}")


def standard_joints(body: Body, first: Frame, last: Frame, spec: JointSpec, clearance: float, ends=('female', 'male'), fits=None):
    """Female at start / male at end (or as declared by ``ends``)."""
    for frame, role, inward, name in ((first, ends[0], 1, 'Giunto inizio'), (last, ends[1], -1, 'Giunto fine')):
        if role in ('male', 'female'):
            add_joint(body, frame, spec, role, inward, clearance, f'{name} ({"maschio" if role == "male" else "femmina"})', fits)
