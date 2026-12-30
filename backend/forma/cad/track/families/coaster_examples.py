"""Curated example circuits of the roller coaster family (see track/examples.py).

All closed: every one is checked by tests/test_track_examples.py (closure,
floor, crossing headroom, supports not standing on lower track) and run with the
vehicle simulator by tests/test_track_coaster.py (0 errors).

Gravity rules (rolling friction 0.03: every 100 mm of track costs 3 mm of height):
after the chain lift the track only goes down overall: no level stretch at height
without a drop first, a loop of 300 mm needs a 400 mm lift; brakes before the station.
"""

# Train (lead car ~62 mm tall above the deck underside) + deck: 3 levels of 25 mm.
CROSSING_CLEARANCE = 75.

EXAMPLES = [
    dict(
        id='family_oval',
        label='Giostra per famiglie',
        description='Stazione, catena di 4 livelli, discesa in curva a metà altezza, seconda discesa e ritorno '
                    'dolce ai freni: il primo giro per tutti.',
        items=['brake_run', 'station', 'lift_4', 'drop_2', 'curve_90_m', 'curve_90_m', 'drop_2',
               'straight_l', 'straight_l', 'straight_l', 'straight_xs', 'curve_90_m', 'curve_90_m'],
        vehicle=True,
        tags=['ovale', 'chiuso', 'famiglia', '4 livelli'],
    ),
    dict(
        id='airtime_hills',
        label='Colline a gravità zero',
        description='Catena di 4 livelli, curva sopraelevata a ferro di cavallo e una fila di colline che fanno '
                    '“volare” i passeggeri.',
        items=['brake_run', 'station', 'lift_4', 'drop_2', 'banked_180',
               'drop_2', 'airtime_hill', 'airtime_hill', 'straight_s', 'banked_180'],
        vehicle=True,
        tags=['ovale', 'chiuso', 'colline', '4 livelli'],
    ),
    dict(
        id='figure_eight',
        label='Otto con incrocio',
        description='Catena fino a 8 livelli, poi il treno scende girando e passa sopra la stazione prima della '
                    'discesa mozzafiato e del secondo anello.',
        items=['brake_run', 'station', 'lift_4', 'lift_4', 'drop_2', 'curve_90_m', 'curve_90_m', 'drop_2',
               'straight_xl', 'straight_l', 'straight_xs', 'straight_xs', 'curve_90_m', 'straight_s', 'straight_l',
               'drop_4', 'curve_90_m_dx', 'straight_xs', 'curve_90_m_dx', 'straight_l', 'straight_xs', 'curve_90_m_dx'],
        tags=['otto', 'chiuso', 'incrocio', '8 livelli'],
    ),
    dict(
        id='thrill_loop',
        label='Giro della morte e cavatappi',
        description='Torre di catena di 16 livelli e quattro discese mozzafiato: il treno entra veloce nel giro '
                    'della morte, poi cavatappi, collina e il lungo rettilineo di ritorno ai freni.',
        items=['brake_run', 'station', 'lift_4', 'lift_4', 'lift_4', 'lift_4', 'drop_4', 'drop_4', 'drop_4', 'drop_4',
               'loop', 'straight_s', 'curve_90_m', 'curve_90_m', 'corkscrew', 'airtime_hill', 's_curve',
               'straight_xl', 'straight_xl', 'straight_xl', 'straight_xl', 'straight_xl', 'straight_xl',
               'straight_m', 'straight_s', 'curve_90_m', 'curve_90_m'],
        tags=['chiuso', 'loop', 'cavatappi', '16 livelli'],
    ),
    dict(
        id='helix_tower',
        label='Elica a più livelli',
        description='Catena di 8 livelli, poi un’elica inclinata di 360° scende di 4 livelli girando su sé stessa; '
                    'grande curva e ritorno ai freni.',
        items=['brake_run', 'station', 'lift_4', 'lift_4', 'drop_2', 'helix', 'drop_2', 'curve_90_l', 'curve_90_l',
               's_curve', 'straight_xl', 'straight_xl', 'straight_xl', 'straight_l', 'straight_s', 'straight_xs',
               'curve_90_m', 'curve_90_m'],
        tags=['chiuso', 'elica', 'più livelli', '8 livelli'],
    ),
]
