"""Ready terrariums the guided path starts from (every one is a valid command)."""


def _m(id, kind, on=None, **kw):
    return dict(id=id, kind=kind, on=on, **kw)


def _wood(*sides):
    return {s: dict(fill='wood') for s in sides}


def _leaf(kind='door', **kw):
    return dict(fill=kind, fittings=True, **kw)


def _bay(id, on, label, side='center'):
    """One heated bay of the cabinet: double door with a mesh strip above."""
    return _m(id, 'habitat', on, label=label, align_x=side, width=870, depth=620, height=560, lip_height=0,
              sides=dict(front=_leaf('double_door', band='above', band_fill='mesh', band_height=60), **_wood('back', 'left', 'right', 'bottom', 'top')),
              equipment=[dict(type='heat_mat', mount='floor', length=400, width=280), dict(type='led_bar', mount='ceiling', length=600),
                         dict(type='temp_probe', mount='floor', y=-200)])


_NEON = dict(type='neon_t5', mount='ceiling', y=60, length=400)
_CLIMATE = dict(type='temp_humidity', mount='back', x=150, y=40)

PRESETS = [
    dict(id='classic', label='Classico con cassettiera', hint='Base con due cassetti, vano con ante scorrevoli, coperchio in rete',
         modules=[_m('base', 'drawers', width=800, depth=450, height=260, sides=_wood('back', 'left', 'right', 'bottom', 'top'), drawers=dict(rows=1, columns=2)),
                  _m('vano', 'habitat', 'base', width=800, depth=450, height=450, lip_height=60,
                     sides=dict(front=dict(fill='sliding'), left=dict(fill='glass'), right=dict(fill='glass'), **_wood('back', 'bottom')),
                     equipment=[_NEON, _CLIMATE]),
                  _m('tetto', 'lid', 'vano', width=800, depth=450, height=40, sides=dict(top=dict(fill='mesh')))]),
    dict(id='tower', label='Torre a piani', hint='Cassetti, elettronica e due piani, quello in alto più piccolo',
         modules=[_m('base', 'drawers', width=800, depth=500, height=220, sides=_wood('back', 'left', 'right', 'bottom', 'top'), drawers=dict(rows=1, columns=2)),
                  _m('elettronica', 'electronics', 'base', width=800, depth=500, height=180,
                     sides=dict(front=_leaf('double_door', pane='acrylic', framed=False), **_wood('back', 'left', 'right', 'bottom', 'top')),
                     equipment=[dict(type='controller', mount='floor', x=-150), dict(type='relay', mount='floor'), dict(type='power_supply', mount='floor', x=170)]),
                  _m('piano1', 'habitat', 'elettronica', label='Primo piano', width=800, depth=500, height=420, lip_height=60,
                     sides=dict(front=dict(fill='sliding'), left=dict(fill='glass'), right=dict(fill='glass'), top=dict(fill='wood'), **_wood('back', 'bottom')),
                     equipment=[_NEON, _CLIMATE]),
                  _m('piano2', 'habitat', 'piano1', label='Secondo piano', width=500, depth=400, height=350,
                     sides=dict(front=_leaf(), left=dict(fill='glass'), right=dict(fill='glass'), top=dict(fill='mesh'), **_wood('back', 'bottom')))]),
    dict(id='twins', label='Due vani affiancati', hint='Una base larga che porta due terrari indipendenti',
         modules=[_m('base', 'drawers', width=1000, depth=450, height=260, sides=_wood('back', 'left', 'right', 'bottom', 'top'), drawers=dict(rows=1, columns=3)),
                  *[_m(i, 'habitat', 'base', label=label, align_x=side, width=490, depth=450, height=450, lip_height=50,
                       sides=dict(front=_leaf(hinge=side), left=dict(fill='glass'), right=dict(fill='glass'), top=dict(fill='mesh'), **_wood('back', 'bottom')))
                    for i, label, side in (('sx', 'Vano sinistro', 'left'), ('dx', 'Vano destro', 'right'))]]),
    dict(id='arboreal', label='Verticale per arboricoli', hint='Alto, con anta doppia, piani interni e gambe',
         modules=[_m('gambe', 'legs', width=600, depth=500, height=350, sides=_wood('top')),
                  _m('vano', 'habitat', 'gambe', width=600, depth=500, height=900, lip_height=80, lip_vents=True,
                     sides=dict(front=_leaf('double_door'), left=dict(fill='mesh'), right=dict(fill='glass'), top=dict(fill='mesh'), **_wood('back', 'bottom')),
                     shelves=[dict(height=380, width=260, depth=250, side='left'), dict(height=620, width=260, depth=250, side='right')])]),
    dict(id='tub', label='Con vaschetta estraibile', hint='Vaschetta in plastica da 80 × 55 cm su guide di legno, anta laterale metà plexiglas e metà rete',
         modules=[_m('vano', 'habitat', width=870, depth=620, height=560,
                     sides=dict(front=dict(fill='glass'), left=dict(fill='glass'), top=dict(fill='mesh'),
                                right=_leaf(pane='acrylic', leaf_panel='mesh'), **_wood('back', 'bottom')),
                     tub=dict(width=800, depth=550, height=200, pull='right'))]),
    dict(id='irrigated', label='Su gambe con irrigazione', hint='Ripiano basso con tanica e pompa, ugelli, luce e raccordo per il tubo dei roditori',
         modules=[_m('gambe', 'legs', width=870, depth=620, height=450, low_shelf=130, feet='levelling', sides=_wood('top'),
                     equipment=[dict(type='water_tank', mount='floor', x=-200), dict(type='pump', mount='floor', x=60)]),
                  _m('vano', 'habitat', 'gambe', width=870, depth=620, height=600,
                     sides=dict(front=dict(fill='glass'), left=dict(fill='acrylic'), top=dict(fill='mesh'), right=_leaf(leaf_panel='mesh'), **_wood('back', 'bottom')),
                     equipment=[dict(type='led_bar', mount='ceiling', length=700), dict(type='mist_nozzle', mount='ceiling', x=-200, y=150),
                                dict(type='mist_nozzle', mount='ceiling', x=200, y=150), dict(type='tube_port', mount='left', y=-150)])]),
    dict(id='cabinet', label='Mobile a quattro vani', hint='Due per due, ogni vano con ante, tappetino riscaldante, sonda e luce; termostato a 4 canali sotto',
         modules=[_m('gambe', 'legs', width=1744, depth=620, height=300, low_shelf=110, sides=_wood('top'),
                     equipment=[dict(type='thermostat_4', mount='floor')]),
                  _bay('bs', 'gambe', 'Vano basso sinistro', 'left'), _bay('bd', 'gambe', 'Vano basso destro', 'right'),
                  _bay('as', 'bs', 'Vano alto sinistro'), _bay('ad', 'bd', 'Vano alto destro')]),
    dict(id='single', label='Solo un vano', hint='Parti da un pezzo solo e aggiungi il resto',
         modules=[_m('vano', 'habitat', width=600, depth=400, height=400,
                     sides=dict(front=dict(fill='sliding'), left=dict(fill='glass'), right=dict(fill='glass'), top=dict(fill='mesh'), **_wood('back', 'bottom')))]),
]
