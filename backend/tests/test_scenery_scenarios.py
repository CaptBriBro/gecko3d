"""Ready scenarios: every recipe must give pieces that can really be made."""
import pytest

from forma.cad.scenery import plan, run_command
from forma.cad.scenery.props import registry as R
from forma.cad.scenery.scenarios import SCENARIOS
from forma.domain.scenery import ScenerySettings


def put(command, path, value):
    *keys, last = path.split('.')
    for k in keys:
        command = command.setdefault(k, {})
    command[last] = value


def made(item, pick):
    """The command of an item with its choice number ``pick``; the gates sized on the train."""
    import copy
    c = dict(kind='scenery', **copy.deepcopy(item['command']))
    for i, (path, options) in enumerate(item['choices'].items()):
        put(c, path, options[(pick + i) % len(options)])
    if item['role'] == 'gate':
        c['prop']['values']['fits_for'] = 'train'
    return c


ITEMS = [(s['theme'], i) for s in SCENARIOS for i in range(len(s['items']))]
RECIPE = {s['theme']: s for s in SCENARIOS}


def test_one_scenario_for_every_theme_and_each_choice_exists():
    assert [s['theme'] for s in SCENARIOS] == [t for t in R.THEMES if t != 'common']
    for s in SCENARIOS:
        roles = [i['role'] for i in s['items']]
        assert 'gate' in roles and roles.count('hero') == 1 and 'near' in roles and 'scatter' in roles
        for i in s['items']:
            lo, hi = i['count']
            assert 0 <= lo <= hi and i['variants'] >= 1
            ScenerySettings.model_validate(dict(kind='scenery', **i['command']))
            for path, options in i['choices'].items():
                for o in options:
                    c = dict(kind='scenery', element=i['command']['element'])
                    c.update({k: dict(v) if isinstance(v, dict) else v for k, v in i['command'].items()})
                    if 'prop' in c:
                        c['prop']['values'] = dict(c['prop']['values'])
                    put(c, path, o)
                    checked = ScenerySettings.model_validate(c)
                    if checked.element == 'prop':
                        R.values(checked.prop)
            if i['role'] == 'gate':
                R.load()
                assert 'fits_for' in R.PIECES[i['command']['prop']['piece']].fields


@pytest.mark.parametrize('pick', [0, 1])
@pytest.mark.parametrize('theme,n', ITEMS)
def test_every_piece_of_a_scenario_is_a_closed_solid(theme, n, pick):
    c = made(RECIPE[theme]['items'][n], pick)
    parts, _ = run_command(c)
    assert parts and all(p['_shape'].isValid() and p['_shape'].Volume() > 0 for p in parts)
    assert min(p['_shape'].BoundingBox().zmin + p['position'][2] for p in parts) > -6 and plan(c)['steps']


@pytest.mark.parametrize('style', ['stone', 'wood', 'red'])
@pytest.mark.parametrize('who', list(R.vehicles()))
def test_bridges_for_every_track(who, style):
    parts, _ = run_command(dict(kind='scenery', element='prop', split=False, prop=dict(piece='bridge', values=dict(style=style, fits_for=who))))
    assert len(parts) == 3 and all(p['_shape'].isValid() for p in parts)
