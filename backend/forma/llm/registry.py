"""Composition boundary: configured profiles are allowlisted server-side, credentials stay server-side."""
import json
import os
from dataclasses import dataclass
from urllib.parse import urlsplit
from .provider import DesignProvider
from .adapters import ChatCompletionsProvider, OllamaProvider
from ..core.errors import InvalidInput


@dataclass(frozen=True)
class ProviderProfile:
    id: str
    label: str
    adapter: str
    base_url: str
    model: str
    api_key_env: str = ''
    vision: bool = False


class ProviderRegistry:
    def __init__(self, profiles=(), factories=None):
        self.profiles={p.id:p for p in profiles}
        self.factories=factories if factories is not None else {'chat_completions':ChatCompletionsProvider,'ollama':OllamaProvider}
        for p in profiles:
            url=urlsplit(p.base_url)
            if p.adapter not in self.factories or not p.id or not p.model or url.scheme not in ('http','https') or not url.hostname or url.username or url.password or url.query or url.fragment:
                raise ValueError(f'Profilo LLM non valido: {p.id}')
            if url.scheme=='http' and url.hostname not in ('localhost','127.0.0.1','::1'):
                raise ValueError('Usa HTTPS per provider remoti')

    @classmethod
    def load(cls):
        raw=os.environ.get('FORMA_LLM_PROFILES','[]')
        rows=json.loads(raw)
        if not isinstance(rows,list): raise ValueError('FORMA_LLM_PROFILES deve essere una lista JSON')
        profiles=[ProviderProfile(**row) for row in rows]
        if len({p.id for p in profiles})!=len(profiles): raise ValueError('ID profili LLM duplicati')
        return cls(profiles)

    def list(self):
        return [{'id':p.id,'label':p.label,'model':p.model,'vision':p.vision,
                 'ready':not p.api_key_env or bool(os.environ.get(p.api_key_env))} for p in self.profiles.values()]

    def resolve(self, profile_id: str, vision: bool) -> DesignProvider:
        p=self.profiles.get(profile_id)
        if p is None: raise InvalidInput('Seleziona un profilo LLM configurato.')
        if vision and not p.vision: raise InvalidInput('Il profilo selezionato non dichiara supporto immagini.')
        key=os.environ.get(p.api_key_env,'') if p.api_key_env else ''
        if p.api_key_env and not key: raise InvalidInput('Credenziale del profilo non configurata sul server.')
        return self.factories[p.adapter](p.base_url,p.model,key)
