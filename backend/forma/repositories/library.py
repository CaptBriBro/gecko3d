"""Local SQLModel library. Project snapshots never change when the library is edited."""
from sqlmodel import Session,select
from sqlalchemy.exc import IntegrityError
from ..domain.models import Component
from ..core.errors import NotFound,Conflict
from .tables import LibraryComponentRow,StepAssetRow

class LibraryRepository:
    def __init__(self,engine):self.engine=engine
    def all(self):
        with Session(self.engine) as s:return [Component.model_validate_json(r.payload) for r in s.exec(select(LibraryComponentRow).order_by(LibraryComponentRow.id)).all()]
    def save(self,c:Component,replace=False):
        with Session(self.engine) as s:
            row=s.get(LibraryComponentRow,c.id)
            if row and not replace:raise Conflict('Componente già in libreria; confermare sostituzione.')
            if row:row.payload=c.model_dump_json()
            else:row=LibraryComponentRow(id=c.id,payload=c.model_dump_json())
            s.add(row)
            try:s.commit()
            except IntegrityError as e:s.rollback();raise Conflict('Conflitto nella libreria') from e
        return c
    def put_asset(self,id,data):
        with Session(self.engine) as s:
            if s.get(StepAssetRow,id):return
            s.add(StepAssetRow(id=id,payload=data))
            try:s.commit()
            except IntegrityError:s.rollback()
    def get_asset(self,id):
        with Session(self.engine) as s:
            row=s.get(StepAssetRow,id)
            if not row:raise NotFound('File STEP non presente nella libreria locale')
            return bytes(row.payload)
