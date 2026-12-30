import threading
import time

import pytest
from fastapi.testclient import TestClient

from forma.cad import progress
from forma.api.routers.progress import parse_span
from forma.main import create_app


@pytest.fixture(autouse=True)
def fresh():
    progress.clear()
    yield
    progress.clear()


def test_noop_without_task():
    assert not progress.active()
    progress.report(1, 2, 'x')
    progress.stage('x')
    progress.heartbeat()
    with progress.span(0, .5):
        progress.fraction(.3)
    assert list(progress.each([1, 2])) == [1, 2]
    with progress.task(None):
        progress.report(1, 2)
    with progress.task(''):
        progress.report(1, 2)
    assert progress.get('missing') is None


def test_nested_spans_map_into_parent_range_and_never_go_back():
    with progress.task('job', label='Inizio'):
        assert progress.active()
        with progress.span(0, .5, 'Mura'):
            progress.report(1, 2)                       # 0.25 overall
            assert progress.get('job')['fraction'] == pytest.approx(.25)
            with progress.span(.5, 1):                  # 0.25–0.5
                progress.report(1, 2, 'Torre 1 di 2')   # 0.375
                snap = progress.get('job')
                assert snap['fraction'] == pytest.approx(.375) and snap['label'] == 'Torre 1 di 2'
        progress.report(0, 10, 'indietro?')
        assert progress.get('job')['fraction'] == pytest.approx(.5)   # monotonic
        with progress.span(.5, 1):
            for _ in progress.each(range(4), 'Decoro'):
                pass
        assert progress.get('job')['label'].startswith('Decoro')
        assert not progress.get('job')['done']
    snap = progress.get('job')
    assert snap['done'] and snap['fraction'] == 1 and snap['error'] is None
    assert snap['elapsed'] >= 0 and snap['idle_seconds'] >= 0 and snap['updated_at'] >= snap['started_at']


def test_request_spans_share_one_bar():
    with progress.task('two', span=(0, .8)):
        progress.report(1, 2)
    snap = progress.get('two')
    assert snap['fraction'] == pytest.approx(.8) and not snap['done']
    with progress.task('two', span=(.8, 1)):
        progress.report(1, 2)
        assert progress.get('two')['fraction'] == pytest.approx(.9)
    assert progress.get('two')['done']
    with progress.task('two'):                          # span from 0 restarts the entry
        assert progress.get('two')['fraction'] == 0


def test_errors_are_recorded():
    with pytest.raises(ValueError):
        with progress.task('bad'):
            raise ValueError('rotto')
    snap = progress.get('bad')
    assert snap['error'] == 'rotto' and not snap['done']


def test_cancel_stops_at_next_checkpoint():
    started = threading.Event()
    result = {}

    def worker():
        try:
            with progress.task('long'):
                for i in range(1000):
                    started.set()
                    progress.report(i, 1000)
                    time.sleep(.005)
            result['finished'] = True
        except progress.Cancelled:
            result['cancelled'] = True

    t = threading.Thread(target=worker)
    t.start()
    assert started.wait(5)
    assert progress.get('long')['fraction'] < 1    # the poller sees the job while it runs
    assert progress.cancel('long') is True
    t.join(5)
    assert result == {'cancelled': True}
    snap = progress.get('long')
    assert snap['cancelled'] and snap['error'] == 'Calcolo annullato' and not snap['done']


def test_cancel_before_start_and_unknown():
    assert progress.cancel('early') is False
    with pytest.raises(progress.Cancelled):
        with progress.task('early'):
            pass
    assert issubclass(progress.Cancelled, Exception) and not issubclass(progress.Cancelled, ValueError)


def test_entries_expire(monkeypatch):
    with progress.task('old'):
        pass
    now = time.time()
    monkeypatch.setattr(progress, '_now', lambda: now + progress.EXPIRE_SECONDS + 1)
    assert progress.get('old') is None


def test_parse_span():
    assert parse_span('0,0.85') == (0, .85)
    assert parse_span(None) == (0, 1)
    assert parse_span('x') == (0, 1)
    assert parse_span('0.9,0.1') == (0, 1)
    assert parse_span('-1,2') == (0, 1)


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app('sqlite://', tmp_path / 'no-frontend')) as c:
        c.headers['X-Forma-Token'] = c.get('/api/session').json()['token']
        yield c


BOX = {'id': 'b1', 'name': 'Blocco', 'type': 'box', 'position': [0, 0, 5], 'rotation': [0, 0, 0], 'scale': [1, 1, 1],
       'params': {'width': 20, 'depth': 20, 'height': 10}, 'color': '#888888', 'visible': True, 'cuts': []}


def test_endpoint_reports_mesh_progress_and_cancel(client):
    assert client.get('/api/progress/nope').status_code == 404
    r = client.post('/api/cad/mesh', json={'objects': [BOX], 'check_interference': False},
                    headers={'X-Progress-Id': 'p1', 'X-Progress-Span': '0.5,1'})
    assert r.status_code == 200 and not r.json()['errors']
    snap = client.get('/api/progress/p1').json()
    assert snap['done'] and snap['fraction'] == 1 and snap['label'].startswith('Anteprima 3D')
    assert set(snap) >= {'fraction', 'label', 'started_at', 'updated_at', 'elapsed', 'idle_seconds', 'done', 'error'}
    # without header: unchanged behaviour
    assert client.post('/api/cad/mesh', json={'objects': [BOX], 'check_interference': False}).status_code == 200
    # cancelled job: clean 409, recorded for the poller
    assert client.post('/api/progress/p2/cancel').json()['cancelled']
    r = client.post('/api/cad/mesh', json={'objects': [BOX], 'check_interference': False}, headers={'X-Progress-Id': 'p2'})
    assert r.status_code == 409 and r.json()['cancelled']
    assert client.get('/api/progress/p2').json()['error'] == 'Calcolo annullato'
