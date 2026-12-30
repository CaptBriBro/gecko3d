"""Curated example circuits of the toy car track family (see track/examples.py)."""

# Cars are ~30 mm tall above the deck underside: 2 levels of 20 mm.
CROSSING_CLEARANCE = 40.

EXAMPLES = [
    dict(
        id='oval',
        label='Ovale da corsa',
        description='Partenza/arrivo, due rettilinei e quattro curve: il circuito più semplice.',
        items=['start_finish', 'straight_m', 'curve_90', 'curve_90', 'straight_m', 'straight_m', 'curve_90', 'curve_90'],
        vehicle=True,
        tags=['ovale', 'chiuso', 'a terra'],
    ),
    dict(
        id='parabolica',
        label='Circuito delle paraboliche',
        description='Due curve paraboliche sopraelevate di 180° e una chicane su ogni rettilineo.',
        items=['start_finish', 'chicane', 'straight_l', 'parabolica', 'chicane', 'straight_l', 'straight_m', 'parabolica'],
        vehicle=True,
        tags=['ovale', 'chiuso', 'sopraelevate', 'a terra'],
    ),
    dict(
        id='grand_prix',
        label='Gran premio con corsia box',
        description='Rettilineo dei box, partenza/arrivo, due curve sopraelevate e due chicane: un vero circuito da GP.',
        items=['pit_lane', 'start_finish', 'banked_90', 'chicane', 'banked_90', 'straight_l', 'straight_m', 'curve_90',
               'chicane_dx', 'curve_90'],
        vehicle=True,
        tags=['chiuso', 'box', 'chicane', 'a terra'],
    ),
    dict(
        id='figure_eight',
        label='Otto con cavalcavia',
        description='Un ramo sale di 4 livelli e scavalca l’altro su un ponte reticolare, poi ridiscende con una lunga '
                    'rampa.',
        items=['start_finish', 'chicane_dx', 'straight_m', 'curve_90', 'ramp_up_4', 'chicane_dx', 'curve_90', 'curve_90',
               'straight_l', 'straight_m', 'straight_m', 'bridge', 'curve_90_dx', 'ramp_down_4', 'curve_90_dx',
               'curve_90_dx'],
        tags=['otto', 'chiuso', 'ponte', 'incrocio', '4 livelli'],
    ),
    dict(
        id='stunt_course',
        label='Percorso acrobatico',
        description='Giro della morte e due trampolini con rampa di atterraggio: per le auto più veloci.',
        items=['start_finish', 'loop', 'jump_kicker', 'jump_landing', 'curve_90', 'curve_90',
               'jump_kicker', 'jump_landing', 'straight_l', 'curve_90', 'curve_90_l'],
        tags=['chiuso', 'loop', 'salti', 'a terra'],
        # the loop takes single cars only (car_simkin.NO_TRAILERS): simulate the lead alone
        train=dict(modules=0),
    ),
    dict(
        id='spiral_ramp',
        label='Rampa a spirale',
        description='Un’elica di 360° porta le auto 4 livelli più in alto, curve larghe in quota e lunga rampa di ritorno a terra.',
        items=['start_finish', 'straight_l', 'helix', 'curve_90_l', 'curve_90_l', 'ramp_down_4', 'curve_90_l', 'curve_90'],
        tags=['chiuso', 'elica', 'più livelli', '4 livelli'],
    ),
]
