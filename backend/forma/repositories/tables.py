"""SQLModel persistence entities, intentionally independent from the HTTP layer."""
from sqlalchemy import Column, Text
from sqlmodel import Field, SQLModel


class ProjectRow(SQLModel, table=True):
    __tablename__ = 'projects'
    id: str = Field(primary_key=True)
    revision: int = Field(default=0, nullable=False)
    # Store a versioned aggregate atomically; preserve the existing SQLite schema.
    payload: str = Field(sa_column=Column(Text, nullable=False))

from sqlalchemy import LargeBinary

class LibraryComponentRow(SQLModel, table=True):
    __tablename__='library_components'
    id: str=Field(primary_key=True)
    payload: str=Field(sa_column=Column(Text,nullable=False))

class StepAssetRow(SQLModel, table=True):
    __tablename__='step_assets'
    id: str=Field(primary_key=True)
    payload: bytes=Field(sa_column=Column(LargeBinary,nullable=False))

class DatasheetAssetRow(SQLModel, table=True):
    __tablename__='datasheet_assets'
    id: str=Field(primary_key=True)
    filename: str
    pages: int
    payload: bytes=Field(sa_column=Column(LargeBinary,nullable=False))
