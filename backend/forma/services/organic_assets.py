"""Local, immutable GLB originals. Structural inspection only, never a mesh/B-rep conversion.
The archive is local to the Forma data directory and associated by project id.
"""
from hashlib import sha256
from pathlib import Path
import os, re, tempfile
from uuid import uuid4
from pydantic import BaseModel, ConfigDict, Field
from modelli_3d import ispeziona_glb as inspect_glb, MAX_BYTES, MAX_JSON  # nucleo GLB centralizzato in mimir

MAX_ASSETS = 128
HEX = re.compile(r'^[0-9a-f]{64}$')
ID = re.compile(r'^[0-9a-f]{32}$')

class OrganicAsset(BaseModel):
    model_config = ConfigDict(extra='forbid',allow_inf_nan=False)
    id: str = Field(pattern=r'^[0-9a-f]{32}$')
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    name: str = Field(min_length=1,max_length=160)
    size: int = Field(gt=0,le=MAX_BYTES)
    source: str = Field(pattern=r'^(local|tripo)$')
    stage: str = Field(pattern=r'^(original|segment|rig|processed)$')
    parent_id: str | None = Field(default=None,pattern=r'^[0-9a-f]{32}$')
    mm_per_unit: float = Field(gt=0,le=1000000)
    meshes: int = Field(ge=1)
    primitives: int = Field(ge=1)
    nodes: int = Field(ge=0)
    skins: int = Field(ge=0)
    animations: int = Field(ge=0)
    materials: int = Field(ge=0)
    images: int = Field(ge=0)
    tripo_ref: str | None = Field(default=None,pattern=r'^[A-Za-z0-9._:-]{1,128}$')


def atomic_write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.tmp-')
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

class OrganicArchive:
    def __init__(self,root):self.root=Path(root)
    def _project(self,project_id):
        if not isinstance(project_id,str) or not 1<=len(project_id)<=200:raise ValueError('ID progetto non valido')
        return self.root/sha256(project_id.encode()).hexdigest()
    def list(self,project_id):
        folder=self._project(project_id)/'entries'
        return [self.get(project_id,p.stem) for p in sorted(folder.glob('*.json')) if ID.fullmatch(p.stem)]
    def get(self,project_id,asset_id):
        if not isinstance(asset_id,str) or not ID.fullmatch(asset_id):raise ValueError('ID asset non valido')
        path=self._project(project_id)/'entries'/(asset_id+'.json')
        if not path.is_file():raise ValueError('Asset non trovato in questo progetto')
        ref=OrganicAsset.model_validate_json(path.read_bytes())
        if ref.id!=asset_id:raise ValueError('Identità asset discordante')
        return ref
    def add(self,project_id,data,*,name,mm_per_unit,source='local',stage='original',parent_id=None,tripo_ref=None):
        if not isinstance(name,str) or any(ord(c)<32 or ord(c)==127 for c in name):raise ValueError('Nome asset non valido')
        if len(self.list(project_id))>=MAX_ASSETS:raise ValueError('Limite asset progetto raggiunto')
        if stage=='original' and parent_id is not None:raise ValueError('Originale senza genitore')
        if stage!='original':
            if parent_id is None:raise ValueError('Derivato: selezionare un genitore esistente')
            self.get(project_id,parent_id)
        meta=inspect_glb(data); digest=sha256(data).hexdigest()
        ref=OrganicAsset(id=uuid4().hex,sha256=digest,name=name,size=len(data),source=source,stage=stage,parent_id=parent_id,mm_per_unit=mm_per_unit,tripo_ref=tripo_ref,**meta)
        folder=self._project(project_id); blob=folder/'blobs'/(digest+'.glb')
        if blob.exists():
            if blob.stat().st_size!=len(data) or sha256(blob.read_bytes()).hexdigest()!=digest:raise ValueError('Originale archiviato danneggiato')
        else:atomic_write(blob,data)
        atomic_write(folder/'entries'/(ref.id+'.json'),ref.model_dump_json(indent=2).encode())
        return ref
    def read(self,project_id,asset_id):
        ref=self.get(project_id,asset_id);path=self._project(project_id)/'blobs'/(ref.sha256+'.glb')
        if not path.is_file() or path.stat().st_size!=ref.size:raise ValueError('File originale mancante o danneggiato')
        data=path.read_bytes()
        if sha256(data).hexdigest()!=ref.sha256:raise ValueError('Hash originale discordante')
        return ref,data
