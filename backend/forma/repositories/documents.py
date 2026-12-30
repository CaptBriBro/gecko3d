"""Immutable content-addressed documents, stored in the same local SQLModel database."""
from sqlmodel import Session, select
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from ..core.errors import NotFound, InvalidInput
from ..domain.builder import DatasheetAsset
from .tables import DatasheetAssetRow

class DocumentRepository:
    MAX_TOTAL_BYTES=250_000_000
    def __init__(self,engine): self.engine=engine
    def all(self):
        with Session(self.engine) as s:
            rows=s.exec(select(DatasheetAssetRow.id,DatasheetAssetRow.filename,DatasheetAssetRow.pages,func.length(DatasheetAssetRow.payload))).all()
            return [DatasheetAsset(sha256=id,filename=name,pages=pages,size=size) for id,name,pages,size in rows]
    def get(self,id):
        with Session(self.engine) as s:
            row=s.get(DatasheetAssetRow,id)
            if row is None:raise NotFound('PDF non presente nell’archivio locale')
            data=bytes(row.payload)
            return DatasheetAsset(sha256=row.id,filename=row.filename,pages=row.pages,size=len(data)),data
    def put(self,ref,data):
        with Session(self.engine) as s:
            row=s.get(DatasheetAssetRow,ref.sha256)
            if row:return DatasheetAsset(sha256=row.id,filename=row.filename,pages=row.pages,size=len(row.payload))
            total=s.exec(select(func.coalesce(func.sum(func.length(DatasheetAssetRow.payload)),0))).one()
            if total+len(data)>self.MAX_TOTAL_BYTES:raise InvalidInput('Archivio PDF pieno (250 MB).')
            s.add(DatasheetAssetRow(id=ref.sha256,filename=ref.filename,pages=ref.pages,payload=data))
            try:s.commit()
            except IntegrityError:
                s.rollback();return self.get(ref.sha256)[0]
            return ref
