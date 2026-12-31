"""Commands for the canonical electrical netlist; no second schematic database."""
from typing import Literal
from pydantic import Field
from .models import Model, Project, Endpoint, SymbolPlace

class SchematicCommand(Model):
    action: Literal['connect','disconnect','rename','delete','merge','place']
    first: Endpoint | None = None
    second: Endpoint | None = None
    net_id: str | None = None
    other_net_id: str | None = None
    name: str | None = Field(default=None,max_length=100)
    places: dict[str,SymbolPlace] | None = Field(default=None,max_length=100)   # 'place': instance id -> position

class SchematicRequest(Model):
    project: Project
    command: SchematicCommand

class SchematicResult(Model):
    project: Project
    message: str
