"""Independent physical realization of the canonical netlist, in millimetres.
Hole coordinates are zero-based (row, column); groups are electrical, not geometry.
"""
from typing import Literal
from math import isfinite
from pydantic import Field, model_validator
from .models import Model, Project, Endpoint

Hole = tuple[int, int]

class PrototypeBoard(Model):
    id: str = Field(pattern=r'^[A-Za-z0-9_-]{1,40}$')
    kind: Literal['breadboard', 'perfboard', 'stripboard', 'terminal_block']
    rows: int = Field(ge=1, le=100)
    columns: int = Field(ge=1, le=100)
    pitch: float = Field(default=2.54, gt=0, le=10)
    origin: tuple[float,float,float] = (0,0,0)
    # Coordinates relative to the first hole, in local board axes.
    x_positions: list[float] | None = Field(default=None, max_length=100)
    y_positions: list[float] | None = Field(default=None, max_length=100)
    rotation: Literal[0,90,180,270] = 0
    margin: float = Field(default=2, gt=0, le=50)
    thickness: float = Field(default=1.6, gt=0, le=200)
    hole_diameter: float | None = Field(default=None, gt=0, le=5)
    split: int | None = Field(default=None, ge=1)
    groups: list[list[Hole]] | None = Field(default=None, max_length=1000)
    cuts: list[Hole] = Field(default_factory=list, max_length=5000) # edge after (row, column)

    # Generic explicit contact carrier; only HybridService derives PCB contacts from routed copper.
    terminal_positions: list[tuple[float,float,float]] | None = Field(default=None,max_length=100)
    terminal_modes: list[Literal['internal','solder','plug']] | None = Field(default=None,max_length=100)
    terminal_rect: tuple[float,float,float,float] | None = None
    terminal_height: float = Field(default=0,ge=0,le=500)

    @model_validator(mode='after')
    def topology(self):
        if self.kind=='terminal_block':
            if self.rows!=1 or self.terminal_positions is None or self.terminal_modes is None or self.terminal_rect is None or len(self.terminal_positions)!=self.columns or len(self.terminal_modes)!=self.columns or self.x_positions is not None or self.y_positions is not None:
                raise ValueError('Terminali espliciti: una riga, coordinate, modi e rettangolo obbligatori')
            x0,y0,x1,y1=self.terminal_rect
            if x1<=x0 or y1<=y0 or any(not x0<=x<=x1 or not y0<=y<=y1 or not -self.thickness<=z<=self.terminal_height for x,y,z in self.terminal_positions):
                raise ValueError('Terminale fuori ingombro dichiarato')
        elif self.terminal_positions is not None or self.terminal_modes is not None or self.terminal_rect is not None or self.terminal_height:
            raise ValueError('Campi terminali riservati ai contatti espliciti')
        if self.kind!='terminal_block' and self.thickness>50:raise ValueError('Spessore basetta oltre 50 mm')
        for values, count in ((self.x_positions,self.columns),(self.y_positions,self.rows)):
            if values is not None and (len(values)!=count or values[0]!=0 or
                any(not isfinite(v) or v<0 or v>1000 for v in values) or
                any(b<=a for a,b in zip(values,values[1:]))):
                raise ValueError('Coordinate fori: partire da zero, ordine crescente e numero corretto')
        if self.rows*self.columns > 5000: raise ValueError('Massimo 5000 fori per basetta')
        if self.cuts:
            if self.kind != "stripboard" or self.groups is not None:
                raise ValueError("Tagli espliciti solo su stripboard standard, senza groups")
            if len(set(self.cuts)) != len(self.cuts) or any(not (0<=r<self.rows and 0<=c<self.columns-1) for r,c in self.cuts):
                raise ValueError("Taglio duplicato o fuori striscia")
        if self.groups is not None:
            if self.split is not None: raise ValueError('Scegliere gruppi espliciti oppure split')
            seen=set()
            for g in self.groups:
                if len(g)<2: raise ValueError('Gruppo conduttivo: almeno due fori')
                for r,c in g:
                    if not (0<=r<self.rows and 0<=c<self.columns) or (r,c) in seen:
                        raise ValueError('Foro fuori basetta o ripetuto nei gruppi')
                    seen.add((r,c))
        elif self.kind=='breadboard':
            if self.split is None or self.split>=self.columns:
                raise ValueError('Breadboard: specificare split tra le colonne o gruppi reali')
        elif self.split is not None: raise ValueError('Split riservato alla breadboard')
        return self

class HoleRef(Model):
    board: str
    row: int = Field(ge=0)
    column: int = Field(ge=0)
    def key(self): return (self.board,self.row,self.column)

class PinPlacement(Model):
    endpoint: Endpoint
    hole: HoleRef

class FootprintMount(Model):
    instance_id: str
    anchor: HoleRef
    anchor_pin: str
    source: Literal['pins','footprint'] = 'pins'
    rotation: Literal[0,90,180,270] = 0
    side: Literal['top','bottom'] = 'top'
    tolerance: float = Field(default=.15, gt=0, le=.5)
    lead_diameter: float | None = Field(default=None, gt=0, le=5)
    standoff: float = Field(default=0, ge=0, le=50)

class PrototypeWire(Model):
    first: HoleRef
    second: HoleRef
    kind: Literal['jumper','soldered_wire','solder_bridge','hybrid_wire']

class PrototypeRecipe(Model):
    boards: list[PrototypeBoard] = Field(min_length=1,max_length=32)
    placements: list[PinPlacement] = Field(default_factory=list,max_length=400)
    mounts: list[FootprintMount] = Field(default_factory=list,max_length=100)
    wires: list[PrototypeWire] = Field(default_factory=list,max_length=800)

    @model_validator(mode='after')
    def references(self):
        ids={b.id:b for b in self.boards}
        if len(ids)!=len(self.boards): raise ValueError('ID basette duplicati')
        if sum(b.rows*b.columns for b in self.boards)>20000: raise ValueError('Massimo 20000 fori totali')
        def check(h):
            b=ids.get(h.board)
            if b is None or h.row>=b.rows or h.column>=b.columns: raise ValueError('Foro inesistente')
        pins=set()
        for p in self.placements:
            check(p.hole); k=(p.endpoint.instance_id,p.endpoint.pin)
            if k in pins: raise ValueError('Pin posizionato più volte')
            pins.add(k)
        mounted=set()
        for m in self.mounts:
            check(m.anchor)
            if m.instance_id in mounted or any(k[0]==m.instance_id for k in pins):
                raise ValueError('Istanza montata più volte o con pin manuali concorrenti')
            if ids[m.anchor.board].kind=='terminal_block':raise ValueError('Montaggio su terminali espliciti non consentito')
            if ids[m.anchor.board].kind=='breadboard' and m.side=='bottom':
                raise ValueError('Breadboard: montaggio solo dal lato superiore')
            mounted.add(m.instance_id)
        seen=set()
        for w in self.wires:
            check(w.first); check(w.second)
            a,b=w.first.key(),w.second.key(); key=tuple(sorted((a,b)))
            if a==b or key in seen: raise ValueError('Collegamento identico o duplicato')
            seen.add(key)
            if w.kind=='solder_bridge' and (a[0]!=b[0] or ids[a[0]].kind not in ('perfboard','stripboard') or abs(a[1]-b[1])+abs(a[2]-b[2])!=1):
                raise ValueError('Ponte di stagno: due fori adiacenti sulla stessa basetta saldabile')
            modes=[terminal_mode(ids[h.board],h.column) for h in (w.first,w.second)]
            if 'internal' in modes:raise ValueError('Terminale interno non disponibile per cablaggio')
            if w.kind=='hybrid_wire' and set(modes)!={'plug','solder'}:
                raise ValueError('Filo ibrido: un terminale breadboard e uno saldabile')
            if w.kind=='soldered_wire' and any(m!='solder' for m in modes):
                raise ValueError('Non saldare sulla breadboard')
        return self

def terminal_mode(board,column):
    return board.terminal_modes[column] if board.kind=='terminal_block' else 'plug' if board.kind=='breadboard' else 'solder'

class PrototypeRequest(Model):
    project: Project
    recipe: PrototypeRecipe


class PrototypeRoutingOptions(Model):
    max_wire_length: float = Field(default=250, gt=0, le=2000)
    max_new_wires: int = Field(default=200, ge=0, le=800)
    solder_pad_capacity: int = Field(default=3, ge=2, le=4)
    prefer_solder_bridges: bool = True
    suggest_strip_cuts: bool = False
    allow_wired_strip_cuts: bool = False
    max_new_cuts: int = Field(default=100, ge=0, le=5000)
    pair_budget: int = Field(default=300000, ge=1, le=300000)
    max_bridge_span: float = Field(default=3, gt=0, le=5)

class PrototypeRoutingRequest(PrototypeRequest):
    options: PrototypeRoutingOptions = Field(default_factory=PrototypeRoutingOptions)

class PrototypeApprovalRequest(PrototypeRoutingRequest):
    approval_token: str = Field(pattern=r'^[a-f0-9]{64}$')
    confirmed: bool = False
    allow_partial: bool = False
