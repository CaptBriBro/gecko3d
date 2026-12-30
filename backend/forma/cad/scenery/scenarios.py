"""Ready scenarios: which pieces, how many and how different. Where they stand is decided on the tracks of the scene.

Roles: ``gate`` over a straight stretch of track, ``hero`` the big piece, ``near`` beside the track and
facing it, ``scatter`` wherever there is room. ``choices`` are drawn at random, so every run is different.
"""


def use(role, piece, lo, hi=None, gap=6., variants=1, mix=None, **values):
    """``mix``: {field: options to draw from}."""
    return _item(role, lo, hi, gap, variants, dict(element='prop', prop=dict(piece=piece, values=values)), {f'prop.values.{k}': v for k, v in (mix or {}).items()})


def trees(lo, hi, kinds, height, gap=4., variants=3, **tree):
    return _item('scatter', lo, hi, gap, variants, dict(element='tree', tree=dict(tree, height=height[0])), {'tree.kind': kinds, 'tree.height': list(height)})


def lamps(lo, hi, style):
    return _item('near', lo, hi, 6., 1, dict(element='lamp', lamp=dict(style=style)), {})


def _item(role, lo, hi, gap, variants, command, choices):
    return dict(role=role, count=[lo, hi or lo], variants=variants, gap=gap, command=command, choices=choices)


SCENARIOS = [
    dict(theme='maya', label='Tempio Maya', hint='Piramide con la cascata, archi in rovina, teste di pietra e giungla', items=[
        use('gate', 'ruin_arch', 1, 2, variants=2, mix=dict(style=['corbel', 'lintel', 'broken'])),
        use('hero', 'pyramid', 1, gap=10, water=True, mix=dict(style=['tablero', 'blocks', 'ruin'], temple=['comb', 'hut'])),
        use('near', 'head', 1, 2, variants=2, mix=dict(style=['olmec', 'mask', 'skull'])),
        use('near', 'statue', 1, mix=dict(pose=['offering', 'calm', 'chacmool'])),
        use('near', 'torch', 2, 4, mix=dict(style=['post', 'brazier'])),
        use('scatter', 'column', 1, 3, variants=2, mix=dict(style=['drums', 'square', 'twisted'], broken=[.3, .6, .9])),
        use('scatter', 'glyphs', 1, 2),
        trees(4, 7, ['palm', 'broadleaf', 'bush'], (45, 60, 75))]),
    dict(theme='forest', label='Bosco incantato', hint='Tronco cavo abitato, arco di radici, funghi e lanterne', items=[
        use('gate', 'root_arch', 1, mix=dict(roots=[3, 4, 5], twist=[.3, .55, .8])),
        use('gate', 'log', 0, 1, style='tunnel'),
        use('hero', 'hollow_trunk', 1, gap=10, mix=dict(top=['roof', 'broken', 'mushroom'], windows=[3, 5, 7])),
        use('near', 'lantern', 2, 4, variants=2, mix=dict(shape=['4', '6'], height=[52., 62., 75.])),
        use('near', 'mushroom', 1, 3, variants=2, mix=dict(color=['red', 'violet', 'blue'], shape=['dome', 'cone', 'bell'])),
        use('scatter', 'log', 1, 2, style='hollow', mix=dict(length=[60., 80.])),
        use('scatter', 'fern', 3, 6, gap=3, variants=3, mix=dict(style=['fern', 'grass', 'broad'], height=[20., 28., 36.])),
        trees(5, 9, ['broadleaf', 'conifer', 'bush'], (55, 75, 95))]),
    dict(theme='crystal', label='Grotta di cristallo', hint='Galleria con le gemme, stalattiti, cristalli luminosi e cascatelle', items=[
        use('gate', 'gallery', 1, 2, mix=dict(color=['blue', 'violet'])),
        use('hero', 'cascade', 1, gap=8, mix=dict(steps=[2, 3])),
        use('near', 'crystals', 3, 5, variants=3, mix=dict(color=['blue', 'violet', 'ice'], height=[32., 48., 64.], count=[6, 9, 12])),
        use('near', 'ropeposts', 1, 2, mix=dict(top=['lantern', 'crystal'])),
        use('scatter', 'niche', 1, mix=dict(content=['crystals', 'water'])),
        use('scatter', 'stalactites', 2, 4, variants=2, mix=dict(kind=['up', 'column'], look=['stone', 'glow'])),
        use('scatter', 'rocks', 1, 3, variants=2, mix=dict(shape=['heap', 'corner'], height=[30., 45.]))]),
    dict(theme='steampunk', label='Porto steampunk', hint='Caldaie, ciminiere, gru, pontili e ingranaggi', items=[
        use('gate', 'bridge', 1, style='wood'),
        use('hero', 'crane', 1, gap=10, mix=dict(tower=['lattice', 'brick'], angle=[20., 35.])),
        use('near', 'gauge', 1, 2, mix=dict(frame=['bolts', 'gear'])),
        use('near', 'pipework', 1, 2, mix=dict(wheels=[1, 2, 3])),
        use('near', 'gears', 1, mix=dict(style=['spokes', 'holes'], count=[2, 3])),
        use('scatter', 'boiler', 1, 2, variants=2, mix=dict(shape=['vertical', 'horizontal'], color=['copper', 'brass'])),
        use('scatter', 'chimney', 1, 2, variants=2, mix=dict(style=['iron', 'brick', 'copper'], height=[70., 95.])),
        use('scatter', 'pier', 1, 2, mix=dict(shape=['straight', 'end'])),
        lamps(2, 4, 'single')]),
    dict(theme='japan', label='Villaggio giapponese', hint='Torii sulla pista, pagoda, casette, lanterne e giardino zen', items=[
        use('gate', 'torii', 1, 2, mix=dict(style=['myojin', 'shinmei'])),
        use('hero', 'pagoda', 1, gap=10, mix=dict(storeys=[3, 4, 5], roofs=['tile', 'red', 'green'])),
        use('near', 'toro', 2, 4, variants=2, mix=dict(style=['kasuga', 'yukimi', 'oribe'])),
        use('scatter', 'jhouse', 1, 3, variants=2, mix=dict(style=['hip', 'gable', 'tower'], roofs=['tile', 'red'])),
        use('scatter', 'zen', 1, mix=dict(rake=['lines', 'waves'])),
        use('scatter', 'bridge', 1, style='red'),
        use('scatter', 'jfence', 1, 2, modules=1, mix=dict(style=['bamboo', 'picket'])),
        trees(3, 6, ['broadleaf', 'conifer', 'bush'], (40, 55, 70))]),
    dict(theme='ice', label='Zona ghiacciata', hint='Arco di ghiaccio, cime innevate, lastroni e rocce gelate', items=[
        use('gate', 'icearch', 1, 2, mix=dict(icicle=[6., 12., 18.])),
        use('hero', 'icepeak', 1, gap=10, mix=dict(peaks=[2, 3, 4], height=[90., 115.])),
        use('near', 'crystals', 1, 3, variants=2, color='ice', stone='snow', mix=dict(height=[30., 45., 60.])),
        use('scatter', 'frozen', 2, 4, variants=2, mix=dict(top=['snow', 'shards', 'both'], height=[24., 34.])),
        use('scatter', 'floes', 1, 2, mix=dict(top=['snow', 'cracks'])),
        trees(3, 6, ['conifer'], (40, 55, 75))]),
    dict(theme='cyberpunk', label='Città cyberpunk', hint='Grattacieli, insegne al neon, maxischermi e passerelle', items=[
        use('gate', 'walkway', 1, 2, mix=dict(style=['gate', 'tube', 'open'], color=['violet', 'cyan', 'magenta'])),
        use('hero', 'tower', 1, gap=10, floors=5, width=56, depth=48, setback=1, mix=dict(style=['mix', 'grid', 'bands'], color=['cyan', 'magenta'])),
        use('near', 'neon', 2, 4, variants=3, mix=dict(symbols=['writing', 'arrows', 'circuit', 'circles'], color=['cyan', 'magenta', 'green', 'amber'])),
        use('near', 'screen', 1, mix=dict(art=['bars', 'wave', 'pixels', 'radar'])),
        use('near', 'vending', 1, 3, variants=2, mix=dict(shape=['machine', 'kiosk'], color=['green', 'cyan', 'magenta'])),
        use('scatter', 'tower', 2, 4, variants=2, mix=dict(floors=[2, 3, 4], style=['grid', 'bands', 'slits'], roof=['antennas', 'tech', 'heliport'], color=['cyan', 'violet', 'magenta'])),
        use('scatter', 'antenna', 1, 2, variants=2, mix=dict(shape=['dish', 'mast']))]),
    dict(theme='volcano', label='Vulcano', hint='Il vulcano con le colate, fiumi di lava e rocce incandescenti', items=[
        use('gate', 'gallery', 1, gems=False, stone='basalt'),
        use('hero', 'volcano', 1, gap=10, smoke=True, mix=dict(streams=[3, 4, 5], crater=[30., 38.])),
        use('near', 'lavarocks', 1, 3, variants=2, mix=dict(count=[1, 2, 3])),
        use('scatter', 'lavaflow', 1, 2, mix=dict(shape=['river', 'fork', 'pool'])),
        use('scatter', 'rocks', 2, 4, variants=2, stone='basalt', mix=dict(shape=['heap', 'corner'], height=[24., 40.])),
        use('scatter', 'crystals', 1, 2, color='red', stone='basalt')]),
]
