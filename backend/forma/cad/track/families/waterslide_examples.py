"""Curated example courses of the waterslide family (see track/examples.py).

Waterslides are open courses: they start from the tower at ``elevation`` and
every piece goes down, so they must end on the floor in a pool or basin.
"""

# Rider (~45 mm above the channel underside) + channel: 2 levels of 30 mm.
CROSSING_CLEARANCE = 60.

EXAMPLES = [
    dict(
        id='straight_drop',
        label='Discesa diritta',
        description='Torre di tre piani, una discesa dolce e una più ripida dritte fino alla piscina.',
        items=['start_tower', 'drop_1', 'drop_2', 'splash_pool'],
        elevation=90,
        closed=False,
        vehicle=True,
        tags=['aperto', 'dritto', '3 livelli'],
    ),
    dict(
        id='wave_family',
        label='Onde per famiglie',
        description='Una discesa dolce, poi due discese a onda separate da una curva a S: dolce e divertente, finisce nella piscina.',
        items=['start_tower', 'drop_1', 'wave_drop', 's_curve_l', 'wave_drop', 'splash_pool'],
        elevation=180,
        closed=False,
        vehicle=True,
        tags=['aperto', 'onde', 'famiglia', '6 livelli'],
    ),
    dict(
        id='helix_slide',
        label='Torre con elica',
        description='Una discesa dolce e una a onda portano a un’elica di 360° che scende di tre piani, poi '
                    'un ultimo tratto verso la piscina.',
        items=['start_tower', 'drop_1', 'wave_drop', 'helix_3_l', 'drop_1', 'splash_pool'],
        elevation=210,
        closed=False,
        tags=['aperto', 'elica', '7 livelli'],
    ),
    dict(
        id='tube_ride',
        label='Canale, tubo e canale',
        description='Canale aperto, raccordo nel tubo chiuso con discese e una curva, poi di nuovo all’aperto fino alla '
                    'vasca.',
        items=['start_tower', 'drop_1', 'open_to_tube', 'tube_drop', 'tube_curve_90', 'tube_drop', 'tube_to_open',
               'drop_1', 'splash_pool'],
        elevation=150,
        closed=False,
        tags=['aperto', 'tubo', '5 livelli'],
    ),
    dict(
        id='hairpins',
        label='Doppio tornante',
        description='Due tornanti di 180° in versi opposti, con brevi discese tra l’uno e l’altro.',
        items=['start_tower', 'drop_1', 'curve_180_l', 'drop_1', 'curve_180_r', 'splash_pool'],
        elevation=180,
        closed=False,
        tags=['aperto', 'tornanti', '6 livelli'],
    ),
    dict(
        id='big_tower_bowl',
        label='Torre grande con catino',
        description='Torre di sette piani, discesa ripida di quattro piani, giro nel catino a parete inclinata e arrivo '
                    'in piscina.',
        items=['start_tower', 'drop_4', 'bowl_180', 'drop_2', 'splash_pool'],
        elevation=210,
        closed=False,
        tags=['aperto', 'catino', 'più livelli', '7 livelli'],
    ),
]
