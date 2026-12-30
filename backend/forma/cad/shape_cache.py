"""Memory + disk cache of generated parts (exact B-rep), keyed by their recipe.

* key  = sha256(namespace, canonical JSON payload, CODE SALT). The salt hashes the
  generator sources (track + castle packages, the shared B-rep kit, their domain
  models) and the CadQuery/OCP versions: any code change invalidates old entries.
* memory: small LRU of part *templates*; callers always get copies (fresh ids,
  deep-copied metadata, the same immutable shapes).
* disk: ``data/cache/cad/<key>.fmc`` (binary BRep via BinTools, ~10x faster than
  STEP and bit-exact), atomic writes, size-bounded LRU eviction by mtime.

Env: ``FORMA_CAD_CACHE=0`` disables the disk layer, ``FORMA_CAD_CACHE_DIR``
moves it, ``FORMA_CAD_CACHE_MB`` bounds it (default 2048).
"""
from __future__ import annotations

import copy
import functools
import hashlib
import io
import json
import os
import struct
import threading
import time
import uuid
from collections import OrderedDict
from pathlib import Path

MAGIC = b'FMC2'
_MEM_MAX = 256
_lock = threading.Lock()
_mem: 'OrderedDict[str, tuple]' = OrderedDict()   # key -> (parts templates, extra)
_salt: str | None = None
_puts = 0

_PKG = Path(__file__).resolve().parent             # forma/cad
_SALT_SOURCES = ('track', 'castle', 'brep_kit.py', 'occ_fast.py', 'shape_cache.py',
                 '../domain/track.py', '../domain/castle.py')


# ---------------------------------------------------------------------------- keys
def code_salt() -> str:
    """Hash of every generator source file (+ kernel versions), computed once per process."""
    global _salt
    if _salt is None:
        h = hashlib.sha256()
        for rel in _SALT_SOURCES:
            p = (_PKG / rel).resolve()
            files = sorted(p.rglob('*.py')) if p.is_dir() else [p]
            for f in files:
                if f.parent == _FAMILIES and f.name != '__init__.py':
                    continue  # per family: see family_salt
                if f.is_file():
                    h.update(str(f.relative_to(_PKG.parent)).encode())
                    h.update(f.read_bytes())
        try:
            import cadquery
            import OCP
            h.update(f'{cadquery.__version__}|{getattr(OCP, "__version__", "")}'.encode())
        except Exception:  # pragma: no cover
            pass
        _salt = h.hexdigest()[:16]
    return _salt


def canonical(payload) -> str:
    return json.dumps(payload, sort_keys=True, separators=(',', ':'), default=str)


_FAMILIES = (_PKG / 'track' / 'families').resolve()
_family_salts: dict[str, str] = {}


def family_salt(fid: str) -> str:
    """Hash of one track family's own modules (``families/<fid>*.py``): editing the coaster
    does not invalidate the cached trains or castles."""
    if fid not in _family_salts:
        h = hashlib.sha256()
        for f in sorted(_FAMILIES.glob(f'{fid}*.py')):
            h.update(f.name.encode())
            h.update(f.read_bytes())
        _family_salts[fid] = h.hexdigest()[:16]
    return _family_salts[fid]


@functools.lru_cache(maxsize=1)
def scenery_salt() -> str:
    """Hash of the scenery generators."""
    h = hashlib.sha256((_PKG / '../domain/scenery.py').resolve().read_bytes())
    h.update((_PKG / '../domain/village.py').resolve().read_bytes())
    for f in sorted((_PKG / 'scenery').rglob('*.py')):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:16]


@functools.lru_cache(maxsize=1)
def terrarium_salt() -> str:
    """Hash of the terrarium generator: editing it leaves tracks and castles cached."""
    h = hashlib.sha256((_PKG / '../domain/terrarium.py').resolve().read_bytes())
    for f in sorted((_PKG / 'terrarium').glob('*.py')):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:16]


@functools.lru_cache(maxsize=1)
def robot_salt() -> str:
    """Hash of the robot generator, with its catalogue of real parts."""
    h = hashlib.sha256((_PKG / '../domain/robot.py').resolve().read_bytes())
    for f in sorted((_PKG / 'robot').glob('*.py')):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:16]


def all_family_salts() -> dict:
    for f in _FAMILIES.glob('*.py'):
        if f.name != '__init__.py':
            family_salt(f.stem.split('_')[0])
    return dict(_family_salts)


def key_for(namespace: str, payload) -> str:
    salt = code_salt()
    fam = payload.get('family') if isinstance(payload, dict) else None
    if isinstance(fam, str) and fam.isidentifier():
        salt += ':' + family_salt(fam)
    if isinstance(payload, dict) and payload.get('kind') == 'terrarium':
        salt += ':' + terrarium_salt()
    if isinstance(payload, dict) and payload.get('kind') == 'scenery':
        salt += ':' + scenery_salt()
    if isinstance(payload, dict) and payload.get('kind') == 'robot':
        salt += ':' + robot_salt()
    return hashlib.sha256(f'{namespace}\n{canonical(payload)}\n{salt}'.encode()).hexdigest()


def command_payload(command) -> dict:
    """Recipe of a pydantic command *including which fields were set explicitly*
    (some generators use ``model_fields_set``, e.g. a preset's own default size)."""
    return dict(full=command.model_dump(mode='json', exclude={'replace_group'}),
                set=command.model_dump(mode='json', exclude={'replace_group'}, exclude_unset=True))


# ---------------------------------------------------------------------------- parts
def copy_parts(parts):
    """Independent part dicts (fresh scene ids) sharing the immutable shapes."""
    out = []
    for p in parts:
        q = {k: copy.deepcopy(v) for k, v in p.items() if k != '_shape'}
        if '_shape' in p:
            q['_shape'] = p['_shape']
        if 'id' in q:
            q['id'] = str(uuid.uuid4())
        out.append(q)
    return out


def _unique_shapes(parts):
    shapes, index, seen = [], [], {}
    for p in parts:
        s = p.get('_shape')
        if s is None:
            index.append(-1)
            continue
        k = id(s)
        if k not in seen:
            seen[k] = len(shapes)
            shapes.append(s)
        index.append(seen[k])
    return shapes, index


def write_shapes(shapes) -> bytes:
    from OCP.BinTools import BinTools
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    comp, b = TopoDS_Compound(), BRep_Builder()
    b.MakeCompound(comp)
    for s in shapes:
        b.Add(comp, s.wrapped)
    from OCP.BinTools import BinTools_FormatVersion
    buf = io.BytesIO()
    BinTools.Write_s(comp, buf, False, False, BinTools_FormatVersion.BinTools_FormatVersion_CURRENT)  # no meshes
    return buf.getvalue()


def read_shapes(data: bytes):
    import cadquery as cq
    from OCP.BinTools import BinTools
    from OCP.TopoDS import TopoDS_Shape, TopoDS_Iterator
    comp = TopoDS_Shape()
    BinTools.Read_s(comp, io.BytesIO(data))
    out, it = [], TopoDS_Iterator(comp)
    while it.More():
        out.append(cq.Shape.cast(it.Value()))
        it.Next()
    return out


def _json_default(v):
    if hasattr(v, 'item'):          # numpy scalar
        return v.item()
    if hasattr(v, 'tolist'):        # numpy array
        return v.tolist()
    if isinstance(v, (set, frozenset)):
        return sorted(v)
    raise TypeError(f'not JSON serialisable: {type(v).__name__}')


def dumps(parts, extra=None, mesh=False) -> bytes:
    """Entry bytes: header JSON + binary BRep + preview meshes (``mesh=True`` computes them,
    otherwise only meshes already in ``mesh_cache`` are stored)."""
    import numpy as np
    from . import mesh_cache
    shapes, index = _unique_shapes(parts)
    meta = [{k: v for k, v in p.items() if k != '_shape'} for p in parts]
    brep = write_shapes(shapes)
    meshes, blobs = [], []
    for i, sh in enumerate(shapes):
        m = mesh_cache.local_mesh(sh) if mesh else mesh_cache.peek(sh)
        if m is not None:
            v, t = np.ascontiguousarray(m[0], '<f8'), np.ascontiguousarray(m[1], '<i4')
            meshes.append([i, len(v), len(t)])
            blobs += [v.tobytes(), t.tobytes()]
    head = json.dumps(dict(parts=meta, index=index, extra=extra, brep=len(brep), meshes=meshes,
                           mesh_params=list(mesh_cache.DISPLAY_PARAMS)),
                      default=_json_default).encode()
    return MAGIC + struct.pack('<I', len(head)) + head + brep + b''.join(blobs)


def loads(data: bytes):
    if data[:4] != MAGIC:
        raise ValueError('cache entry: bad magic')
    (n,) = struct.unpack('<I', data[4:8])
    head = json.loads(data[8:8 + n])
    start = 8 + n
    nb = head.get('brep')
    shapes = read_shapes(data[start:start + nb] if nb is not None else data[start:])
    from . import mesh_cache
    # preview meshes made with other display settings (older entries) are dropped, B-reps kept
    if head.get('meshes') and head.get('mesh_params') == list(mesh_cache.DISPLAY_PARAMS):
        import numpy as np
        off = start + nb
        for i, nv, nt in head['meshes']:
            v = np.frombuffer(data, '<f8', nv * 3, off).reshape(-1, 3)
            off += nv * 24
            t = np.frombuffer(data, '<i4', nt * 3, off).reshape(-1, 3).astype(np.int64)
            off += nt * 12
            mesh_cache.put(shapes[i], v.copy(), t)
    parts = []
    for meta, i in zip(head['parts'], head['index']):
        if i >= 0:
            meta['_shape'] = shapes[i]
        parts.append(meta)
    return parts, head.get('extra')


# ---------------------------------------------------------------------------- disk
def _disk_dir() -> Path | None:
    if os.environ.get('FORMA_CAD_CACHE', '1') == '0':
        return None
    d = os.environ.get('FORMA_CAD_CACHE_DIR')
    if d:
        return Path(d)
    data = os.environ.get('FORMA_DATA')
    root = Path(data) if data else _PKG.parents[2] / 'data'
    return root / 'cache' / 'cad'


def _max_bytes() -> int:
    try:
        return int(float(os.environ.get('FORMA_CAD_CACHE_MB', '2048')) * 1024 * 1024)
    except ValueError:
        return 2048 * 1024 * 1024


def _evict(d: Path):
    files = []
    total = 0
    for f in d.glob('*.fmc'):
        try:
            st = f.stat()
        except OSError:
            continue
        files.append((st.st_mtime, st.st_size, f))
        total += st.st_size
    limit = _max_bytes()
    if total <= limit:
        return
    for _, size, f in sorted(files):
        try:
            f.unlink()
        except OSError:
            continue
        total -= size
        if total <= limit * .9:
            break


def disk_get(key: str):
    d = _disk_dir()
    if d is None:
        return None
    f = d / f'{key}.fmc'
    try:
        data = f.read_bytes()
    except OSError:
        return None
    try:
        out = loads(data)
    except Exception:
        try:
            f.unlink()  # corrupt / foreign entry: drop it
        except OSError:
            pass
        return None
    try:
        os.utime(f)  # LRU: recently used
    except OSError:
        pass
    return out


def disk_put(key: str, parts, extra=None, data: bytes | None = None):
    global _puts
    d = _disk_dir()
    if d is None:
        return
    try:
        d.mkdir(parents=True, exist_ok=True)
        data = data if data is not None else dumps(parts, extra)
        tmp = d / f'.{key}.{os.getpid()}.{threading.get_ident()}.tmp'
        tmp.write_bytes(data)
        os.replace(tmp, d / f'{key}.fmc')
        _puts += 1
        if _puts % 16 == 1:
            _evict(d)
    except Exception:  # a full disk or a read-only folder must never break generation
        try:
            tmp.unlink()
        except Exception:
            pass


# ---------------------------------------------------------------------------- API
def mem_get(key: str):
    with _lock:
        hit = _mem.get(key)
        if hit is not None:
            _mem.move_to_end(key)
        return hit


def mem_put(key: str, parts, extra=None):
    with _lock:
        _mem[key] = (parts, extra)
        _mem.move_to_end(key)
        while len(_mem) > _MEM_MAX:
            _mem.popitem(last=False)


def get(key: str):
    """-> (part templates, extra) or None. Templates must not be mutated: use copy_parts."""
    hit = mem_get(key)
    if hit is None:
        hit = disk_get(key)
        if hit is not None:
            mem_put(key, *hit)
    return hit


def put(key: str, parts, extra=None, data: bytes | None = None):
    """Remember parts (templates are copied: the caller may keep mutating its dicts)."""
    tmpl = copy_parts(parts)
    for t, p in zip(tmpl, parts):
        if 'id' in p:
            t['id'] = p['id']
    mem_put(key, tmpl, extra)
    disk_put(key, tmpl, extra, data)


def cached(namespace: str, payload, compute):
    """``compute() -> (parts, extra)`` once per payload; returns (copied parts, extra)."""
    k = key_for(namespace, payload)
    hit = get(k)
    if hit is None:
        parts, extra = compute()
        put(k, parts, extra)
        return parts, extra
    return copy_parts(hit[0]), copy.deepcopy(hit[1])


def clear_memory():
    with _lock:
        _mem.clear()


def stats() -> dict:
    d = _disk_dir()
    n = size = 0
    if d is not None and d.is_dir():
        for f in d.glob('*.fmc'):
            n += 1
            size += f.stat().st_size
    return dict(memory=len(_mem), disk_entries=n, disk_mb=round(size / 2 ** 20, 1), salt=code_salt(), dir=str(d))
