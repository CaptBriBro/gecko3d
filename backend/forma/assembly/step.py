"""STEP B-rep import and explicit normalized placement. No external path resolution."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from math import isfinite
import cadquery as cq
from ..domain.assets import StepReference

class StepGeometry:
    MAX_BYTES=10_000_000
    MAX_SOLIDS=100
    MAX_FACES=5000
    def __init__(self,repository):self.repository=repository
    def read(self,data,rotation=0):
        if not data or len(data)>self.MAX_BYTES:raise ValueError('STEP max 10 MB')
        if not data.lstrip().startswith(b'ISO-10303-21;'):raise ValueError('File STEP Part 21 non valido')
        if rotation not in (0,90,180,270):raise ValueError('Rotazione STEP non valida')
        try:
            with TemporaryDirectory() as d:
                path=Path(d)/'asset.step';path.write_bytes(data);shapes=cq.importers.importStep(str(path)).vals()
            if not shapes:raise ValueError('STEP vuoto')
            s=cq.Compound.makeCompound(shapes);solids=s.Solids()
            if not 1<=len(solids)<=self.MAX_SOLIDS or len(s.Faces())>self.MAX_FACES:raise ValueError('STEP non solido o troppo complesso')
            if not s.isValid():raise ValueError('Geometria STEP non valida')
            # Keep solids only: wires and construction geometry are not mechanical bodies.
            s=cq.Compound.makeCompound(solids).rotate((0,0,0),(0,0,1),rotation)
            b=s.BoundingBox();dims=(b.xlen,b.ylen,b.zlen)
            if not all(isfinite(x) and 0<x<=m for x,m in zip(dims,(500,500,200))):raise ValueError('Dimensioni STEP fuori limite (500 × 500 × 200 mm)')
            return s.translate((-(b.xmin+b.xmax)/2,-(b.ymin+b.ymax)/2,-b.zmin))
        except ValueError:raise
        except Exception as e:raise ValueError('Impossibile importare il modello STEP') from e
    def import_asset(self,data,filename,rotation=0):
        s=self.read(data,rotation);b=s.BoundingBox();id=sha256(data).hexdigest()
        ref=StepReference(asset_id=id,filename=filename,width=b.xlen,length=b.ylen,height=b.zlen,rotation=rotation,solids=len(s.Solids()))
        self.repository.put_asset(id,data);return ref
    def load(self,ref):
        data=self.repository.get_asset(ref.asset_id)
        if sha256(data).hexdigest()!=ref.asset_id:raise ValueError('Hash STEP non corrispondente')
        s=self.read(data,ref.rotation);b=s.BoundingBox()
        if any(abs(a-c)>.001 for a,c in zip((b.xlen,b.ylen,b.zlen),(ref.width,ref.length,ref.height))) or len(s.Solids())!=ref.solids:raise ValueError('Metadati STEP non corrispondenti al file')
        return s
    @staticmethod
    def place(s,i,z):return s.rotate((0,0,0),(0,0,1),i.rotation).translate((i.x,i.y,z))
    @staticmethod
    def mesh(s,id,color='#8eaaa4'):
        v,t=s.tessellate(.08,.2)
        if len(t)>300000:raise ValueError('Mesh STEP troppo complessa')
        return dict(id=id,color=color,vertices=[list(a.toTuple()) for a in v],triangles=[list(a) for a in t])
