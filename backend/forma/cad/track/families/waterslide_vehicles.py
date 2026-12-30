"""Riders for the waterslide family: rings, rafts, a mat, little swimmers, hitch bars.

All shapes are exact B-rep (tori by revolution, stadium tubes by sweeping a
circle along lines + arcs, spheres and cylinders for the figures). Local frame
per contract: origin on the channel centreline at the seat-underside level of a
straight piece, lead toward +X, trailing modules toward -X. Every rider rests
in the round channel with clearance: the rest height of a tube of radius ``rt``
whose centre sits ``rr`` off the axis is computed from the channel radius.
"""
import math

import cadquery as cq

from ....domain.fits import resolve
from ..builder import Body, EPS, Outline, rounded_rect, circle
from ..family import VehicleDef

VEHICLES = [
    VehicleDef('ring_rider', 'Ciambella con bagnante', 'Ciambella gonfiabile con maniglie e un bagnante seduto.', 'lead'),
    VehicleDef('raft_duo', 'Gommone a due posti', 'Gommone ovale con fondo, quattro maniglie e due bagnanti.', 'lead'),
    VehicleDef('sled_mat', 'Materassino con nuotatore', 'Materassino con punta arricciata e un nuotatore sdraiato a pancia in giù.', 'lead'),
    VehicleDef('ring_trailer', 'Ciambella trainata', 'Ciambella con bagnante agganciata dietro con una barra di traino.', 'module'),
    VehicleDef('raft_trailer', 'Gommoncino trainato', 'Piccolo gommone a un posto, agganciato con una barra di traino.', 'module'),
]

RED, GREEN, SKIN, BAR = '#e63946', '#2fbf71', '#ffcf9e', '#4a5568'
RT = 6.          # inflatable tube radius
RR = 13.         # tube centreline offset from the vehicle axis
HITCH = 24.      # pin-to-pin length of a hitch bar
RAFT_A = {'raft_duo': 14., 'raft_trailer': 8.}   # straight half length of the raft tube (duo: 66 mm overall,
                 # short enough for the 180° hairpins, the bowl and the curved tubes)
PIN_D = 3.
LUG_T = 3.


def _section():
    from .waterslide import VC, RI, FLOOR
    return VC, RI, FLOOR


def rest_height(clearance):
    """Height of the tube centres for a rider of section (RR, RT) in the channel."""
    VC, RI, _ = _section()
    gap = max(.6, 2 * clearance)
    return VC - math.sqrt((RI - RT - gap) ** 2 - RR ** 2)


# --- primitives -------------------------------------------------------------
def capsule(b, p0, p1, d, label, cap0=True, cap1=True):
    v = [p1[i] - p0[i] for i in range(3)]
    ln = math.sqrt(sum(c * c for c in v))
    b.cylinder('add', p0, v, d, ln, label)
    if cap0:
        b.sphere('add', p0, d, label + ' giunto')
    if cap1:
        b.sphere('add', p1, d, label + ' estremità')


def inflatable(b, x0, a, zc, label):
    """Torus (a = 0) or stadium tube (a > 0) of section radius RT."""
    if a <= 1e-6:
        b.revolve('add', (x0, 0, zc), (0, 0, 1), (1, 0, 0), circle(RT, RR, 0), 360, label)
        return
    # two half tori joined by two straight cylinders (all exact, shared end discs, glued)
    t = Body('tubolare')
    t.revolve('add', (x0 + a, 0, zc), (0, 0, 1), (0, -1, 0), circle(RT, RR, 0), 180, label + ' prua')
    t.revolve('add', (x0 - a, 0, zc), (0, 0, 1), (0, 1, 0), circle(RT, RR, 0), 180, label + ' poppa')
    for sy in (-1, 1):
        t.cylinder('add', (x0 - a, sy * RR, zc), (1, 0, 0), 2 * RT, 2 * a, label + ' fianco')
    sh = [x for x, _ in t.adds]
    out = sh[0].fuse(*sh[1:], glue=True).clean()
    b.solid('add', out.Solids()[0] if len(out.Solids()) == 1 else t.shape(), label)


def handle(b, x, y, zc, label):
    """Half-ring grab handle standing on top of the tube, along X."""
    b.revolve('add', (x, y, zc + 3.5), (0, -1, 0), (1, 0, 0), circle(1.3, 4.2, 0), 180, label)


def lug(b, x_root, x_pin, zc, label):
    """Flat hitch tab from inside the tube to the pin, with the pin on top."""
    sg = 1 if x_pin > x_root else -1
    x0, x1 = sorted((x_root, x_pin + sg * 4.))
    b.prism('add', (0, 0, zc - LUG_T / 2), (0, 0, 1), (1, 0, 0), rounded_rect(x0, -4., x1, 4., 3.9), LUG_T, label)
    b.zcyl('add', x_pin, 0, zc + LUG_T / 2 - EPS, PIN_D, 4.5, label + ' perno')
    b.sphere('add', (x_pin, 0, zc + LUG_T / 2 + 4.5), PIN_D, label + ' testa perno')


def hitch_bar(x_front_pin, zc, clearance, label='Barra di traino'):
    b = Body(label, BAR, 'vehicle_coupler')
    x0, x1 = x_front_pin - HITCH, x_front_pin
    z0 = zc + LUG_T / 2
    b.prism('add', (0, 0, z0), (0, 0, 1), (1, 0, 0), rounded_rect(x0 - 4., -4., x1 + 4., 4., 3.99), 2.4, label)
    for x in (x0, x1):
        b.zcyl('cut', x, 0, z0 - 1, PIN_D + 2 * clearance + .2, 4.4, label + ' foro')
    return b.part()


# --- figures ----------------------------------------------------------------
def figure_sit(b, x, z_hip, hand_y, hand_z, legs='over', leg_z=None):
    """Little swimmer sitting (torso up), hands on the side handles."""
    top = (x - 1., 0, z_hip + 12.)
    capsule(b, (x, 0, z_hip), top, 9., 'Busto')
    b.sphere('add', (x - 1.5, 0, z_hip + 18.5), 9.4, 'Testa')
    b.sphere('add', (x - 2.2, 0, z_hip + 19.6), 8.6, 'Cuffia')
    for sy in (-1, 1):
        sh = (x - 1., sy * 3.2, z_hip + 9.5)
        capsule(b, sh, (x + 2., sy * hand_y, hand_z), 3., 'Braccio', cap0=False)
        hip = (x + 1., sy * 2.4, z_hip + .5)
        if legs == 'over':
            knee = (x + 12., sy * 3., leg_z)
            capsule(b, hip, knee, 4.2, 'Coscia', cap0=False)
            capsule(b, knee, (x + 23., sy * 3.4, leg_z - 2.), 3.6, 'Gamba', cap0=False)
        else:
            knee = (x + 9., sy * 2.6, z_hip + 3.)
            capsule(b, hip, knee, 4.2, 'Coscia', cap0=False)
            capsule(b, knee, (x + 11., sy * 2.8, z_hip - 2.), 3.6, 'Gamba', cap0=False)


def figure_prone(b, x, z_belly):
    """Swimmer lying face down, head forward, hands on the curled nose."""
    z = z_belly + 4.
    capsule(b, (x - 14., 0, z), (x + 4., 0, z + .6), 8.6, 'Busto')
    b.sphere('add', (x + 10., 0, z + 3.), 9., 'Testa')
    b.sphere('add', (x + 9.2, 0, z + 4.), 8.2, 'Cuffia')
    for sy in (-1, 1):
        capsule(b, (x + 2., sy * 3., z + .5), (x + 15., sy * 6., z + 1.), 2.8, 'Braccio', cap0=False)
        # legs end on the flat of the mat, ahead of its upturned tail
        capsule(b, (x - 13., sy * 2.2, z - .4), (x - 26., sy * 3.2, z - 1.4), 3.8, 'Gamba', cap0=False)


# --- vehicles -----------------------------------------------------------------
def _pins(vid):
    """(front pin dx, rear pin dx) from the vehicle centre."""
    if vid in ('ring_rider', 'ring_trailer'):
        return RR + RT + 5., -(RR + RT + 5.)
    if vid == 'raft_duo':
        return RAFT_A[vid] + RR + RT + 5., -(RAFT_A[vid] + RR + RT + 5.)
    if vid == 'raft_trailer':
        return RAFT_A[vid] + RR + RT + 5., -(RAFT_A[vid] + RR + RT + 5.)
    if vid == 'sled_mat':
        return 30., -36.
    raise ValueError(vid)


def ring(vid, x, zc, color, front, rear, name):
    b = Body(name, color, 'vehicle')
    inflatable(b, x, 0., zc, 'Ciambella')
    for sy in (-1, 1):
        handle(b, x, sy * RR, zc, 'Maniglia')
    f, r = _pins(vid)
    if front:
        lug(b, x + RR + 3., x + f, zc, 'Gancio anteriore')
    if rear:
        lug(b, x - RR - 3., x + r, zc, 'Gancio posteriore')
    rider = Body(name + ' · bagnante', SKIN, 'vehicle_rider')
    figure_sit(rider, x - 1., zc + 1., RR - .5, zc + 10.6, 'over', zc + RT + 2.6 + .6)
    return [b.part(), rider.part()]


def raft(vid, x, zc, color, front, rear, name):
    a = RAFT_A[vid]
    b = Body(name, color, 'vehicle')
    inflatable(b, x, a, zc, 'Tubolare')
    b.prism('add', (0, 0, zc - 4.), (0, 0, 1), (1, 0, 0), rounded_rect(x - a - RR, -RR, x + a + RR, RR, RR - 1e-3), 2., 'Fondo')
    hx = (-a * .6, a * .6) if a > 10 else (1.5,)
    for sy in (-1, 1):
        for dx in hx:
            handle(b, x + dx, sy * RR, zc, 'Maniglia')
    f, r = _pins(vid)
    if front:
        lug(b, x + a + RR + 3., x + f, zc, 'Gancio anteriore')
    if rear:
        lug(b, x - a - RR - 3., x + r, zc, 'Gancio posteriore')
    out = [b.part()]
    seats = (x + max(a * .62, 10.), x - max(a * .62, 10.)) if a > 10 else (x - 2.,)
    for k, sx in enumerate(seats):
        rider = Body(f'{name} · bagnante {k + 1}', SKIN, 'vehicle_rider')
        hand_x = sx
        figure_sit(rider, sx - 3., zc - 2. + 4.5 + .4, RR - .5, zc + 10.6, 'tuck')
        out.append(rider.part())
    return out


def sled(vid, x, zc, color, front, rear, clearance, name):
    VC0, RI, _ = _section()
    gap = max(1.2, 2 * clearance)    # riding gap under the rigid mat (crests of the drops)
    # the mat is curved a little tighter than the channel (radius RI - 3.5) and rests on its
    # floor with ``gap``: its edges stand clear of the walls, so the rigid mat tolerates the
    # sideways offset of its chord in the 150 mm hairpins and the banked bowl
    slack = 3.5
    VC = VC0 - slack + gap
    r_out, th = RI - slack, 2.6
    r_in = r_out - th
    half = math.radians(38)
    b = Body(name, color, 'vehicle')
    # curved mat section concentric with the channel floor, round edges
    ca, sa = math.cos(half), math.sin(half)
    pt = lambda r, s: (s * r * sa, VC - r * ca)
    o = Outline((0, VC - r_out))
    o.arc_to(*pt(r_out, 1), (0, VC))
    rc = th / 2
    o.arc_to(*pt(r_in, 1), ((r_out + r_in) / 2 * sa, VC - (r_out + r_in) / 2 * ca))
    o.arc_to(*pt(r_in, -1), (0, VC), cw=True)
    o.arc_to(*pt(r_out, -1), (-(r_out + r_in) / 2 * sa, VC - (r_out + r_in) / 2 * ca))
    o.arc_to(0, VC - r_out, (0, VC))
    prof = o.profile()
    x0, x1 = x - 26., x + 18.
    b.prism('add', (x0, 0, 0), (1, 0, 0), (0, 1, 0), prof, x1 - x0, 'Materassino')
    # curled nose: the same section revolved about a lateral axis above the front
    rcurl = 12.
    za = VC - r_out + rcurl
    b.revolve('add', (x1, 0, za), (0, -1, 0), (0, 0, -1), prof.mapped(lambda p: (za - p[1], -p[0])), 75, 'Punta arricciata')
    # short upturned tail: the rigid mat's rear corners no longer dig into the inner wall of
    # the 150 mm hairpins (the tail rides the chord's outside)
    b.revolve('add', (x0, 0, za), (0, 1, 0), (0, 0, -1), prof.mapped(lambda p: (za - p[1], p[0])), 30, 'Coda rialzata')
    z_top = VC - r_in
    f, r = _pins(vid)
    if rear:
        # small post carrying the hitch tab at the common lug height
        # two side posts (the swimmer's legs pass between them) and a bridge carrying the hitch tab
        xh = x - 30.     # hitch bridge behind the swimmer's hips (over the tail)
        for sy in (-1, 1):
            b.zcyl('add', xh + 5., sy * 8., z_top, 4., zc - z_top, 'Colonnina gancio')
        b.prism('add', (0, 0, zc - LUG_T / 2), (0, 0, 1), (1, 0, 0), rounded_rect(xh + 1.5, -10.5, xh + 8.5, 10.5, 3.), LUG_T, 'Ponte gancio')
        lug(b, xh + 5., x + r, zc, 'Gancio posteriore')
    rider = Body(name + ' · nuotatore', SKIN, 'vehicle_rider')
    figure_prone(rider, x - 4., z_top + 1.3)
    return [b.part(), rider.part()]


def build_vehicle_parts(vid, x, zc, color, front, rear, clearance, name):
    if vid in ('ring_rider', 'ring_trailer'):
        return ring(vid, x, zc, color, front, rear, name)
    if vid in ('raft_duo', 'raft_trailer'):
        return raft(vid, x, zc, color, front, rear, name)
    if vid == 'sled_mat':
        return sled(vid, x, zc, color, front, rear, clearance, name)
    raise ValueError(f'Veicolo sconosciuto: {vid}')


def build_train(lead, modules, clearance, options, fits=None):
    """``fits``: loose fit of the hitch bar eyes on the pins (None = legacy ``clearance``).

    The riding gap in the channel (``rest_height``) stays on ``clearance``: it is not a printed mate."""
    f = resolve(fits, clearance)
    zc = rest_height(clearance)
    parts = build_vehicle_parts(lead.id, 0., zc, RED, False, bool(modules), clearance, lead.label)
    rear_pin = _pins(lead.id)[1]
    for i, m in enumerate(modules):
        front_dx, rear_dx = _pins(m.id)
        cx = rear_pin - HITCH - front_dx
        parts.append(hitch_bar(rear_pin, zc, f.get('loose'), f'Barra di traino {i + 1}'))
        parts += build_vehicle_parts(m.id, cx, zc, GREEN, True, i < len(modules) - 1, clearance, f'{m.label} {i + 1}')
        rear_pin = cx + rear_dx
    return parts
