"""Stili del castello: unica fonte di verità (servita nel catalogo come ``styles``).

Uno stile decide l'ASPETTO, mai la geometria della pianta:
    masonry       tipo di pietra, fuga, smusso, rugosità, variazione, inserti, intonaco (NON modulo/corso/seme:
                  restano della geometria, così posizioni e altezze non cambiano)
    modifier_preset  pila di modificatori dei mattoni (stone.MODIFIER_PRESETS)
    roof / roof_slope  tetti delle torri: 'peaked' (cono sulle tonde, piramide sulle quadrate) o 'flat'
    crenellation  merli 'guelfa' (squadrati) o 'ghibellina' (a coda di rondine)
    arch / window porte e archi tondi o a sesto acuto; finestre ad arco, acute, quadrate, bifore
    arch_trim / roof_cover  ghiera degli archi ('none', 'brick', 'stone'); tetti in tegole o lastre
    decor         'banners' / 'flags' / 'none' (bandiere sulle torri)
    colors        colori per ruolo (pietra, pietra scura, tetto, legno, stoffa, metallo, mattoni, intonaco)

``resolve_style(command)`` riempie SOLO i campi che l'utente non ha impostato
(``model_fields_set``, ricorsivo su masonry e sulle opzioni mancanti) e conserva
l'insieme dei campi espliciti: la ricetta ``explicit`` resta quella dell'utente, così
cambiare ``style`` e rigenerare restyla lo stesso castello. Tolleranze, giochi e incastri
non sono mai toccati.
"""
from __future__ import annotations

from ...domain.castle import Masonry

_CUT_KEYS = ('style', 'joint', 'joint_depth', 'bevel', 'roughness', 'size_variation')
_FINISH = dict(inserts=0., insert_kind='brick', two_tone=False, plaster=0., plaster_depth=.8)      # no inserts, no plaster
MASONRY_KEYS = _CUT_KEYS + tuple(_FINISH)
OPTION_KEYS = ('arch', 'window', 'merlon_style', 'roof_slope', 'slit', 'flag', 'arch_trim', 'roof_cover')
PEAKED_ROOFS = {'round_tower': 'cone', 'corner_tower': 'cone', 'd_tower': 'cone', 'round_keep': 'cone',
                'square_tower': 'pyramid', 'keep': 'pyramid'}
_NO_STYLE_PREFIX = ('decor_', 'habitat_', 'moat_')   # decor and water keep their own look and options


def _style(id, label, description, masonry, preset, roof, slope, cren, arch, window, slit, decor, colors,
           finish=None, trim='none', cover='tiles'):
    return dict(id=id, label=label, description=description,
                masonry={**dict(zip(_CUT_KEYS, masonry)), **_FINISH, **(finish or {})}, modifier_preset=preset,
                roof=roof, roof_slope=slope, crenellation=cren, arch=arch, window=window, slit=slit, decor=decor,
                arch_trim=trim, roof_cover=cover, colors=colors)


def _colors(stone, stone_dark, roof, wood, cloth, metal='#3d3a38', brick='#a9573c', plaster='#e6dccb', mortar='#a69c8a'):
    return dict(stone=stone, stone_dark=stone_dark, roof=roof, wood=wood, cloth=cloth, metal=metal, brick=brick,
                plaster=plaster, mortar=mortar)


_STYLES = [
    _style('fiabesco', 'Fiabesco', 'Arenaria calda burattata, torri con tetti rossi a punta, merli squadrati, '
           'archi tondi, bandiere e stendardi (come le foto di riferimento).',
           ('ashlar', .6, .5, .8, .45, .4), 'fiabesco', 'peaked', 58, 'guelfa', 'round', 'arch', 'cross', 'banners',
           _colors('#dcc193', '#b99c6e', '#b0402c', '#9a6234', '#2f5d9b')),
    _style('habitat', 'Habitat', 'Variante fiabesca per piccoli animali: spigoli ben arrotondati, pietra liscia senza '
           'schegge taglienti, feritoie semplici (verifica sempre sicurezza e materiali).',
           ('ashlar', .8, .4, 1.2, .2, .3), 'liscio', 'peaked', 55, 'guelfa', 'round', 'arch', 'simple', 'banners',
           _colors('#e0c99f', '#bfa57a', '#b5472f', '#a06a3a', '#2f5d9b')),
    _style('classico', 'Classico medievale', 'Fortezza in pietra grigia squadrata, torri con terrazza merlata '
           'senza tetto, merli guelfi, finestre ad arco.',
           ('ashlar', .5, .5, .5, .4, .25), 'squadrato', 'flat', 58, 'guelfa', 'round', 'arch', 'cross', 'flags',
           _colors('#aaa69e', '#8a8680', '#5d5a56', '#6e5236', '#7a1c1c')),
    _style('gotico', 'Gotico', 'Pietra chiara a conci regolari, archi e finestre a sesto acuto, tetti ripidi in '
           'ardesia, merli a coda di rondine.',
           ('ashlar', .5, .5, .4, .3, .3), 'squadrato', 'peaked', 70, 'ghibellina', 'pointed', 'pointed', 'cross',
           'flags', _colors('#c2bdb2', '#99948b', '#4a5562', '#5a4030', '#3b2a5c')),
    _style('rustico', 'Rustico', 'Pietrame grezzo e irregolare, fughe larghe, tetti bassi color legno, finestre '
           'squadrate, nessuna decorazione.',
           ('rubble', 1.0, .8, 1.0, .85, .7), 'rustico', 'peaked', 48, 'guelfa', 'round', 'square', 'simple', 'none',
           _colors('#9d917e', '#7d7262', '#7a5a3c', '#7a5230', '#5b6b3a')),
    _style('mattoni', 'Mattoni', 'Castello in laterizio: mattoni regolari con fughe chiare, merli ghibellini, '
           'bifore, tetti in coppi.',
           ('brick', .8, .6, .3, .3, .1), 'mattone', 'peaked', 52, 'ghibellina', 'round', 'bifora', 'simple', 'flags',
           _colors('#b5603f', '#93492f', '#8f3b2a', '#7c5230', '#1f4e8e')),
    _style('calcare', 'Calcare consumato', 'Pietra chiara e irregolare, mangiata dal tempo, con tetti bassi in lastre: '
           'case e rocche da presepe.',
           ('worn', .5, .9, .8, .9, .55), 'fiabesco', 'peaked', 46, 'guelfa', 'round', 'arch', 'simple', 'none',
           _colors('#ddd4bf', '#c9bc9f', '#a59c88', '#7a5a3c', '#8a6a3a', mortar='#b8ac94'), dict(two_tone=True), cover='slabs'),
    _style('borgo', 'Sassi e mattoni', 'Sassi tondi senza file con qualche mattone in mezzo, archi in mattoni e tetti '
           'in lastre di pietra.',
           ('fieldstone', .6, 1., .8, .6, .6), 'rustico', 'peaked', 48, 'guelfa', 'round', 'arch', 'simple', 'none',
           _colors('#c0ae90', '#958a7a', '#857d70', '#6f4c2e', '#7a3b2a', mortar='#a39478'), dict(inserts=.12, two_tone=True), 'brick', 'slabs'),
    _style('scrostato', 'Intonaco scrostato', 'Intonaco vecchio caduto a chiazze: sotto si vedono i sassi del muro. '
           'Archi in mattoni.',
           ('fieldstone', .6, .7, .8, .6, .55), 'rustico', 'peaked', 48, 'guelfa', 'round', 'arch', 'simple', 'none',
           _colors('#b3a183', '#8d8171', '#9c5236', '#6b4a2f', '#5b6b3a', plaster='#dccbaa', mortar='#a39478'),
           dict(plaster=.65, two_tone=True), 'brick'),
    _style('presepe', 'Bianco con archi in mattoni', 'Muri bianchi intonacati, archi in mattoni a vista e solo qualche '
           'chiazza scrostata.',
           ('brick', .5, .6, .3, .3, .1), 'mattone', 'peaked', 48, 'guelfa', 'round', 'arch', 'simple', 'none',
           _colors('#b0603f', '#d8d0c0', '#a4553a', '#6b4a2f', '#2f5d9b', brick='#b0603f', plaster='#f1ece0'),
           dict(plaster=.9), 'brick'),
    _style('secco', 'Pietra a secco', 'Pietre piatte posate una sull’altra senza malta: muretti di campagna, stalle e '
           'recinti.',
           ('drystone', .4, .9, .5, .7, .6), 'rustico', 'peaked', 46, 'guelfa', 'round', 'square', 'simple', 'none',
           _colors('#b3a993', '#8f8778', '#7d766a', '#6f5234', '#5b6b3a', mortar='#665d4f'), dict(two_tone=True), trim='stone', cover='slabs'),
]
_BY_ID = {s['id']: s for s in _STYLES}

# default colours of the generators (structures.py, decor_parts.py, moat.py, services.py) -> role
_ROLE_OF_COLOR = {
    '#d2bd96': 'stone', '#d9c59c': 'stone', '#d2b98c': 'stone', '#d9c3a0': 'stone',
    '#b5a07c': 'stone_dark', '#b9a27a': 'stone_dark',
    '#a8412e': 'roof', '#a8382b': 'roof',
    '#8a5a2e': 'wood', '#a8743f': 'wood',
    '#8e1f22': 'cloth', '#b8322a': 'cloth',
    '#4d4d52': 'metal', '#3d3a38': 'metal',
    '#8f8a80': 'roof', '#a9573c': 'brick', '#e6dccb': 'plaster', '#a69c8a': 'mortar',
}
_TINTED_ROLES = ('castle_brick', 'castle_stone')    # per-variant tinted stones: shift the tint


def style_options(s):
    """Structure options set by a style (filled only where missing)."""
    return dict(arch=s['arch'], window=s['window'], merlon_style=s['crenellation'], roof_slope=float(s['roof_slope']),
                slit=s['slit'], flag=s['decor'] != 'none', arch_trim=s['arch_trim'], roof_cover=s['roof_cover'])


def style_roofs(s):
    return {k: (v if s['roof'] == 'peaked' else 'none') for k, v in PEAKED_ROOFS.items()}


def _entry(s):
    d = {k: (dict(v) if isinstance(v, dict) else v) for k, v in s.items()}
    d['options'] = style_options(s)
    d['roofs'] = style_roofs(s)
    c = s['colors']
    d['preview'] = [c['plaster'] if s['masonry']['plaster'] else c['stone'],
                    c['brick'] if s['arch_trim'] == 'brick' else c['stone_dark'], c['roof'], c['cloth']]
    return d


CASTLE_STYLES = [_entry(s) for s in _STYLES]
STYLE_IDS = [s['id'] for s in _STYLES]


def get_style(style_id):
    if style_id not in _BY_ID:
        raise ValueError(f'Stile castello sconosciuto «{style_id}». Disponibili: ' + ', '.join(STYLE_IDS))
    return _BY_ID[style_id]


# ---------------------------------------------------------------------------- resolution
def _copy(model, update):
    """Copy with ``update`` applied, keeping the explicit-field set of ``model``."""
    if not update:
        return model
    out = model.model_copy(update=update)
    out.__pydantic_fields_set__ = set(model.model_fields_set)
    return out


def _masonry(m, s, given):
    if not given:
        m = Masonry(module=m.module, course=m.course, seed=m.seed)
        m.__pydantic_fields_set__ = set()
    return _copy(m, {k: v for k, v in s['masonry'].items() if k not in m.model_fields_set})


def modifier_signature(mods):
    """Short signature of a modifier stack (the UI tells a preset stack from a user-tuned one)."""
    return '|'.join(f'{m.kind}:{round(float(m.amount), 3):g}:{int(m.count)}' for m in mods)


def _resolve_brick(b, s, masonry=None):
    from .stone import preset_modifiers, MODIFIER_PRESETS
    upd = {}
    m = b.masonry
    if s is not None:
        m = masonry if masonry is not None and 'masonry' not in b.model_fields_set else _masonry(b.masonry, s, 'masonry' in b.model_fields_set)
        if m is not b.masonry:
            upd['masonry'] = m
        if b.style is None and 'style' not in b.model_fields_set:
            upd['style'] = s['id']
    if b.modifiers is None:
        opts = dict(b.options)
        pid = str(opts.get('modifier_preset') or (s['modifier_preset'] if s is not None else ''))
        if pid in {p['id'] for p in MODIFIER_PRESETS}:
            mods = preset_modifiers(pid, m)
            opts.update(modifier_preset=pid, modifier_sig=modifier_signature(mods))
            upd.update(modifiers=mods, options=opts)
    return _copy(b, upd)


def _resolve_structure(st, s, masonry=None):
    upd = {}
    if not st.structure.startswith(('decor_', 'habitat_')):
        if 'masonry' not in st.model_fields_set and masonry is not None:
            upd['masonry'] = masonry
        else:
            m = _masonry(st.masonry, s, 'masonry' in st.model_fields_set)
            if m is not st.masonry:
                upd['masonry'] = m
    if not st.structure.startswith(_NO_STYLE_PREFIX):
        if 'roof' not in st.model_fields_set and st.structure in PEAKED_ROOFS:
            upd['roof'] = style_roofs(s)[st.structure]
        missing = {k: v for k, v in style_options(s).items() if k not in st.options}
        if missing:
            upd['options'] = {**st.options, **missing}
        if st.brick is not None and not str(st.brick.options.get('lock_modifiers', '')).lower() in ('1', 'true', 'yes'):
            upd['brick'] = _resolve_brick(st.brick, s)
    if st.style is None:
        upd['style'] = s['id']
    return _copy(st, upd)


def resolve_style(command):
    """Command with the style's look filled into the fields the user did not set (idempotent).

    Without a style only the brick ``options['modifier_preset']`` is resolved (modifiers None)."""
    sid = getattr(command, 'style', None)
    s = get_style(sid) if sid else None
    if command.kind == 'castle_brick':
        return _resolve_brick(command, s)
    if s is None:
        if command.kind == 'castle_structure' and command.brick is not None:
            return _copy(command, dict(brick=_resolve_brick(command.brick, None)))
        return command
    if command.kind == 'castle_structure':
        return _resolve_structure(command, s)
    # castle_layout: shared masonry, placed items, designed brick of the quick build
    upd = {}
    m = _masonry(command.masonry, s, 'masonry' in command.model_fields_set)
    if m is not command.masonry:
        upd['masonry'] = m
    if command.items:
        items = []
        for it in command.items:
            st = it.structure
            mas = m if 'masonry' not in st.model_fields_set else None
            items.append(_copy(it, dict(structure=_resolve_structure(st, s, mas))))
        upd['items'] = items
    if command.quick is not None and command.quick.brick is not None:
        upd['quick'] = _copy(command.quick, dict(brick=_resolve_brick(command.quick.brick, s)))
    return _copy(command, upd)


def style_structure(st, style_id):
    """Planner hook: a generated structure takes the layout's style (explicit kwargs win)."""
    if not style_id:
        return st
    return _resolve_structure(st, get_style(style_id))


# ---------------------------------------------------------------------------- restyle
def _locked(b):
    return str((b.get('options') or {}).get('lock_modifiers', '')).lower() in ('1', 'true', 'yes')


def restyle_payload(command: dict, style_id: str, replace_modifiers: bool | None = None) -> dict:
    """Recipe (JSON) of an existing castle group with a new style: «Cambia stile».

    Look values still equal to the previous style (or every look value, when the group had no
    style) are dropped so the new style fills them; values the user changed are kept. Geometry,
    options that are not look, fits/clearances, outline, variants and interlock are untouched.
    Brick modifier stacks: replaced when they come from a preset (None, or ``modifier_sig`` still
    matching), kept when user-tuned unless ``replace_modifiers``; never when ``lock_modifiers``.
    Same rules as ``restyleCommand`` in frontend/src/lib/editor/castleStyles.ts."""
    import copy
    new = get_style(style_id)
    old = _BY_ID.get(command.get('style') or '')
    out = copy.deepcopy(command)
    out['style'] = new['id']

    def same(value, key, ref):
        return old is None or value == ref(old).get(key)

    def masonry(d):
        m = d.get('masonry')
        if isinstance(m, dict):
            for k in MASONRY_KEYS:
                if k in m and same(m[k], k, lambda s: s['masonry']):
                    del m[k]

    def brick(b):
        if not isinstance(b, dict):
            return
        masonry(b)
        b.pop('style', None)
        if _locked(b):
            return
        opts = b.setdefault('options', {})
        mods = b.get('modifiers')
        preset = mods is None or (opts.get('modifier_sig') is not None and opts.get('modifier_sig') ==
                                  modifier_signature([_Mod(m) for m in mods]))
        if preset or replace_modifiers:
            b['modifiers'] = None
            opts.pop('modifier_preset', None)
            opts.pop('modifier_sig', None)

    def structure(st, nested=False):
        masonry(st)
        sid = st.get('structure', '')
        if not str(sid).startswith(_NO_STYLE_PREFIX):
            if sid in PEAKED_ROOFS and 'roof' in st and same(st['roof'], sid, style_roofs):
                del st['roof']
            o = st.get('options') or {}
            for k in OPTION_KEYS:
                if k in o and same(o[k], k, style_options):
                    del o[k]
        brick(st.get('brick'))
        if nested:
            st.pop('style', None)

    kind = command.get('kind')
    if kind == 'castle_brick':
        brick(out)
        out['style'] = new['id']
    elif kind == 'castle_structure':
        structure(out)
    else:
        masonry(out)
        for it in out.get('items') or []:
            structure(it.get('structure') or {}, nested=True)
        if isinstance(out.get('quick'), dict):
            brick(out['quick'].get('brick'))
    return out


class _Mod:
    def __init__(self, d):
        self.kind, self.amount, self.count = d.get('kind'), d.get('amount', .6), d.get('count', 3)


# ---------------------------------------------------------------------------- colours
def _hex(c):
    c = c.lstrip('#')
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)]


def _shift(color, src, dst):
    a, b, c = _hex(color), _hex(src), _hex(dst)
    return '#' + ''.join(f'{max(0, min(255, a[i] + c[i] - b[i])):02x}' for i in range(3))


def recolor(parts, style_id):
    """Paint generated parts with the style colours (by generator colour, tinted stones shifted)."""
    if not style_id:
        return parts
    col = get_style(style_id)['colors']
    for p in parts:
        c = str(p.get('color') or '').lower()
        role = _ROLE_OF_COLOR.get(c)
        if role:
            p['color'] = col[role]
        elif p.get('mechanical_role') in _TINTED_ROLES and c.startswith('#') and len(c) == 7:
            p['color'] = _shift(c, '#d9c3a0', col['stone'])
    return parts
