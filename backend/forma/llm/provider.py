"""Provider contracts and transport-independent structured output validation."""
from typing import Protocol, TypeVar
from pydantic import BaseModel, ValidationError
from ..domain.design import DesignDraft
from ..core.errors import InvalidInput

T = TypeVar('T', bound=BaseModel)

class DesignProvider(Protocol):
    model: str
    def generate(self, system: str, user: str, images: list[str]) -> DesignDraft: ...

class StructuredProvider(DesignProvider, Protocol):
    def generate_structured(self, system: str, user: str, images: list[str], schema: type[T]) -> T: ...

def parse_structured(content: str, schema: type[T]) -> T:
    try:
        return schema.model_validate_json(content)
    except (ValidationError, TypeError, ValueError) as exc:
        raise InvalidInput('Risposta LLM non conforme allo schema JSON. Correggila o scegli un modello più adatto.') from exc

def parse_draft(content: str) -> DesignDraft:
    return parse_structured(content, DesignDraft)
