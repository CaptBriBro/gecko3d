"""Hybrid realization recipe; terminal order is explicit and stable across placement changes."""
from typing import Literal
from pydantic import Field,model_validator
from .models import Model,Project,Endpoint
from .prototyping import PrototypeBoard,PinPlacement,FootprintMount,PrototypeWire,PrototypeRoutingOptions

class CarrierTerminal(Model):
    endpoint: Endpoint
    mode: Literal['internal','solder','plug']='internal'

class HybridCarrier(Model):
    id: str=Field(pattern=r'^[A-Za-z0-9_-]{1,40}$')
    kind: Literal['pcb','module']
    instances: list[str]=Field(min_length=1,max_length=100)
    terminals: list[CarrierTerminal]=Field(min_length=1,max_length=100)
    origin: tuple[float,float,float]=(0,0,0)
    rotation: Literal[0,90,180,270]=0
    @model_validator(mode='after')
    def validate_carrier(self):
        if len(set(self.instances))!=len(self.instances) or len({(t.endpoint.instance_id,t.endpoint.pin) for t in self.terminals})!=len(self.terminals):raise ValueError('Istanze o terminali duplicati')
        if self.kind=='module' and len(self.instances)!=1:raise ValueError('Modulo commerciale: una istanza')
        if self.kind=='pcb' and any(t.mode=='plug' for t in self.terminals):raise ValueError('PCB: dichiarare solo terminali saldabili THT; connettori ad innesto da integrare separatamente')
        return self

class HybridWire(PrototypeWire):
    # Bind an index to its canonical pin identity to prevent silent reassignment.
    first_terminal: Endpoint | None=None
    second_terminal: Endpoint | None=None

class HybridRecipe(Model):
    boards: list[PrototypeBoard]=Field(default_factory=list,max_length=32)
    carriers: list[HybridCarrier]=Field(min_length=1,max_length=32)
    placements: list[PinPlacement]=Field(default_factory=list,max_length=400)
    mounts: list[FootprintMount]=Field(default_factory=list,max_length=100)
    wires: list[HybridWire]=Field(default_factory=list,max_length=800)
    @model_validator(mode='after')
    def validate_recipe(self):
        ids=[b.id for b in self.boards]+[c.id for c in self.carriers]
        if len(ids)>32 or len(ids)!=len(set(ids)):raise ValueError('ID supporti duplicati o oltre 32')
        if any(b.kind=='terminal_block' for b in self.boards):raise ValueError('Contatti PCB/modulo derivati esclusivamente dai carrier')
        owned=[i for c in self.carriers for i in c.instances]
        if len(owned)!=len(set(owned)):raise ValueError('Istanza assegnata a più carrier')
        if set(owned)&({p.endpoint.instance_id for p in self.placements}|{m.instance_id for m in self.mounts}):raise ValueError('Istanza carrier con posizionamento concorrente')
        if any(p.hole.board not in {b.id for b in self.boards} for p in self.placements) or any(m.anchor.board not in {b.id for b in self.boards} for m in self.mounts):raise ValueError('Posizionamento manuale riservato alle basette')
        carriers={c.id:c for c in self.carriers}
        for w in self.wires:
            for h,e in ((w.first,w.first_terminal),(w.second,w.second_terminal)):
                c=carriers.get(h.board)
                if c:
                    if h.row!=0 or h.column>=len(c.terminals) or e!=c.terminals[h.column].endpoint:
                        raise ValueError('Identità terminale incoerente: aggiornare riferimento e indice')
                elif e is not None:raise ValueError('Identità terminale riservata ai carrier')
        return self

class HybridRequest(Model):
    project: Project
    recipe: HybridRecipe
    options: PrototypeRoutingOptions=Field(default_factory=PrototypeRoutingOptions)

class HybridApprovalRequest(HybridRequest):
    approval_token: str=Field(pattern=r'^[a-f0-9]{64}$')
    confirmed: bool=False
    allow_partial: bool=False
