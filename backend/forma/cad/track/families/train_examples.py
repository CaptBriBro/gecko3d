"""Curated example layouts of the toy train family (see track/examples.py).

The layout planner chains pieces one after the other, so switches would only
work as straights here: sidings are left to the editor.
"""

# Locomotive ~72 mm tall above the deck underside: 4 levels of 20 mm.
CROSSING_CLEARANCE = 80.

EXAMPLES = [
    dict(
        id='simple_oval',
        label='Ovale semplice',
        description='Il primo circuito: due rettilinei lunghi e quattro curve strette.',
        items=['straight_240', 'curve_r1_90', 'curve_r1_90', 'straight_240', 'curve_r1_90', 'curve_r1_90'],
        vehicle=True,
        tags=['ovale', 'chiuso', 'a terra'],
    ),
    dict(
        id='station_bridge',
        label='Ovale con stazione e ponte',
        description='Stazione con banchina da un lato; dall’altro il binario sale di un livello e attraversa un ponte '
                    'reticolare.',
        items=['station', 'straight_240', 'straight_240', 'curve_r1_90', 'curve_r1_90',
               'ramp_up_1', 'bridge_truss', 'ramp_down_1', 'curve_r1_90', 'curve_r1_90'],
        vehicle=True,
        tags=['ovale', 'chiuso', 'stazione', 'ponte', '1 livello'],
    ),
    dict(
        id='countryside',
        label='Giro in campagna',
        description='Ovale largo con curve dolci, stazione, passaggio a livello e galleria.',
        items=['station', 'level_crossing', 'straight_240',
               'curve_r2_45', 'curve_r2_45', 'curve_r2_45', 'curve_r2_45',
               'tunnel', 'straight_240', 'straight_160',
               'curve_r2_45', 'curve_r2_45', 'curve_r2_45', 'curve_r2_45'],
        vehicle=True,
        tags=['ovale', 'chiuso', 'stazione', 'galleria', 'a terra'],
    ),
    dict(
        id='figure_eight_bridge',
        label='Otto con ponte',
        description='Un anello sale con due curve elicoidali e una rampa fino a 4 livelli e scavalca l’altro ramo con un '
                    'ponte; una lunga discesa riporta a terra.',
        items=['station', 'straight_240', 'straight_240', 'straight_240', 'straight_80', 'straight_40',
               'helix_quarter', 'ramp_up_2', 'helix_quarter', 'curve_r1_90',
               'straight_240', 'straight_240', 'straight_160', 'bridge_truss',
               'curve_r1_90_right', 'ramp_down_3', 'ramp_down_1', 'curve_r1_90_right', 'curve_r1_90_right'],
        tags=['otto', 'chiuso', 'ponte', 'incrocio', '4 livelli'],
    ),
    dict(
        id='two_levels',
        label='Due livelli con elica',
        description='Rampa di un livello, mezza elica che sale ancora di due e lunga discesa di tre livelli sul lato '
                    'opposto.',
        items=['station', 'ramp_up_1', 'straight_240', 'helix_half',
               'straight_240', 'ramp_down_3', 'curve_r1_90', 'curve_r1_90'],
        tags=['chiuso', 'elica', 'più livelli', '3 livelli'],
    ),
]
