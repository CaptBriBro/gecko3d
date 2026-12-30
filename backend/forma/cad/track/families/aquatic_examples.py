"""Curated example courses of the aquatic family (see track/examples.py).

Open water courses: they start from the inlet head (pump delivery), climb and
descend in 40 mm levels on the stackable pedestals and come back to the floor,
where the pump / filter sump and the overflow head close the water loop (the
return hose is not modelled).
"""

# Channel + cover (~140 mm) above the base underside: crossings are not used.
CROSSING_CLEARANCE = 180.

EXAMPLES = [
    dict(
        id='night_loop',
        label='Visione notturna',
        description='Come la tavola notturna: testata di ingresso, rettilineo, curva di 30°, salita con gradini, discesa, '
                    'stazione di osservazione e modulo pompa/filtro con testata a troppopieno (ritorno alla pompa).',
        items=['start_cap', 'straight_250', 'curve_30_l', 'ascent_1', 'descent_1', 'station', 'pump_filter', 'end_cap'],
        elevation=0,
        closed=False,
        tags=['aperto', 'salita', 'discesa', 'stazione', 'pompa', '1 livello'],
    ),
    dict(
        id='fish_ladder',
        label='Scala di risalita',
        description='Due salite con gradini a scatto (scala di risalita per pesci), rettilineo in quota coperto e discesa '
                    'a cascata fino alla testata finale.',
        items=['start_cap', 'ascent_1', 'ascent_1', 'straight_500', {'piece': 'descent_2', 'options': {'steps': True}},
               'end_cap'],
        elevation=0,
        closed=False,
        tags=['aperto', 'gradini', 'cascata', '2 livelli'],
    ),
    dict(
        id='tunnel_bend',
        label='Ansa con galleria',
        description='Canale aperto che entra in galleria, curva di 90° in due curve da 45° sotto la copertura ed esce di '
                    'nuovo all’aperto.',
        items=['start_cap', 'tunnel_in', 'curve_45_l', 'curve_45_l', 'tunnel_out', 'end_cap'],
        elevation=0,
        closed=False,
        tags=['aperto', 'galleria', 'curva', 'a terra'],
    ),
    dict(
        id='pump_branch',
        label='Derivazione e pompa (A1 Mini)',
        description='Impianto compatto stampabile su Bambu Lab A1 Mini (piatto 180 mm): testata di ingresso, derivazione a '
                    'T, canale aperto, vasca pompa/filtro e troppopieno.',
        items=[{'piece': p, 'options': {'bed': 180}} for p in ('start_cap', 'tee', 'open_250', 'pump_filter', 'end_cap')],
        elevation=0,
        closed=False,
        tags=['aperto', 'pompa', 'A1 Mini', 'a terra'],
    ),
]
