"""Optional HTTP adapters. Providers are explicitly configured, never selected implicitly."""
import httpx
from .provider import parse_structured
from ..domain.design import DesignDraft
from ..core.errors import InvalidInput


class HTTPProvider:
    def __init__(self, base_url: str, model: str, api_key: str = '', timeout: float = 240):
        self.base_url=base_url.rstrip('/'); self.model=model; self.api_key=api_key; self.timeout=timeout

    def generate(self, system, user, images):
        return self.generate_structured(system,user,images,DesignDraft)

    def post(self, path, payload):
        headers={'Authorization':'Bearer '+self.api_key} if self.api_key else {}
        try:
            with httpx.Client(timeout=self.timeout, trust_env=False, follow_redirects=False) as client:
                r=client.post(self.base_url+path,json=payload,headers=headers)
                r.raise_for_status(); return r.json()
        except httpx.HTTPStatusError as exc:
            raise InvalidInput(f'Provider HTTP {exc.response.status_code}: verifica modello, credenziali e supporto JSON.') from exc
        except (httpx.RequestError, ValueError) as exc:
            raise InvalidInput('Provider non raggiungibile, timeout o risposta non JSON.') from exc


class ChatCompletionsProvider(HTTPProvider):
    """For servers implementing the chat-completions protocol, not tied to a vendor."""
    def generate_structured(self, system, user, images, schema):
        content=user if not images else [{'type':'text','text':user}]+[
            {'type':'image_url','image_url':{'url':'data:image/png;base64,'+im}} for im in images]
        payload={'model':self.model,'messages':[{'role':'system','content':system},{'role':'user','content':content}]}
        # JSON schema is included in the prompt; do not assume provider-specific response_format support.
        try: return parse_structured(self.post('/chat/completions',payload)['choices'][0]['message']['content'],schema)
        except (KeyError, IndexError, TypeError) as exc: raise InvalidInput('Formato risposta del provider non riconosciuto.') from exc


class OllamaProvider(HTTPProvider):
    def generate_structured(self, system, user, images, schema):
        msg={'role':'user','content':user}
        if images: msg['images']=images
        payload={'model':self.model,'stream':False,'format':schema.model_json_schema(),
                 'messages':[{'role':'system','content':system},msg]}
        try: return parse_structured(self.post('/api/chat',payload)['message']['content'],schema)
        except (KeyError, TypeError) as exc: raise InvalidInput('Formato risposta del provider non riconosciuto.') from exc
