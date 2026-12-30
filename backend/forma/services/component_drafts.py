"""Convert reviewed draft data into canonical components, without inventing pads."""
from ..domain.models import Component,Pin,Port
from ..domain.assets import Footprint,FootprintPad
from ..core.errors import InvalidInput
from math import hypot

class ComponentDraftBuilder:
    @staticmethod
    def known(value,label):
        if value is None:raise InvalidInput('Completa il dato mancante: '+label)
        return value

    def build(self,c,component_id,doc,evidence):
        def source(ref):
            if ref and ref.document!=c.document:raise InvalidInput('Documento sorgente non coerente: '+c.name)
            return evidence(ref)
        known=self.known
        width=known(c.width,c.name+' larghezza');length=known(c.length,c.name+' lunghezza')
        pins=[];ports=[];pads=[]
        for p in c.pins:
            x=known(p.x,c.name+' / '+p.name+' X');y=known(p.y,c.name+' / '+p.name+' Y')
            pad_evidence=source(p.pad.source) if p.pad else None
            pins.append(Pin(number=p.number,name=p.name,kind=p.kind,voltage=p.voltage,x=x,y=y,evidence=source(p.source),pad_evidence=pad_evidence))
            if p.pad:
                q=p.pad
                if q.shape=='circle' and abs(q.width-q.length)>1e-6:raise InvalidInput('Pad circolare con diametri discordanti: '+p.name)
                if q.kind=='thru_hole' and (q.side!='both' or q.drill is None or q.drill>=min(q.width,q.length)):raise InvalidInput('Foratura o strati pad non validi: '+p.name)
                if q.kind=='smd' and (q.side=='both' or q.drill is not None):raise InvalidInput('Pad SMD non valido: '+p.name)
                if abs(x)+hypot(q.width,q.length)/2>width/2+10 or abs(y)+hypot(q.width,q.length)/2>length/2+10:raise InvalidInput('Pad troppo distante dal corpo: '+p.name)
                layers={'front':['F.Cu','F.Mask'],'back':['B.Cu','B.Mask'],'both':['*.Cu','*.Mask']}[q.side]
                pads.append(FootprintPad(number=p.number,kind=q.kind,shape=q.shape,x=x,y=y,width=q.width,length=q.length,rotation=q.rotation,drill=[q.drill] if q.drill is not None else [],layers=layers))
        for p in c.ports:
            ports.append(Port(name=p.name,side=p.side,offset=known(p.offset,p.name+' offset'),width=known(p.width,p.name+' larghezza'),height=known(p.height,p.name+' altezza'),bottom=known(p.bottom,p.name+' quota Z'),confirmed=False,evidence=source(p.source)))
        footprint=None
        # A partial padstack must not silently become a real footprint.
        if pads and len(pads)==len(pins):
            footprint=Footprint(name=c.name,filename='datasheet-draft',width=width,length=length,origin=[0,0],pads=pads,provisional=True,warnings=['Footprint provvisorio da datasheet, non abilitato alla fabbricazione. Importare un footprint verificato.'])
        comp=Component(id=component_id,name=c.name,width=width,length=length,height=known(c.height,c.name+' altezza'),pcb_thickness=known(c.pcb_thickness,c.name+' spessore PCB'),source=doc.filename+' · '+', '.join('p. '+str(r.page) for r in c.sources),verified=False,datasheet_ids=[doc.sha256] if doc.sha256 else [],evidence=[source(r) for r in c.sources],pins=pins,ports=ports,footprint=footprint)
        if comp.height<comp.pcb_thickness:raise InvalidInput('Altezza inferiore allo spessore PCB: '+c.name)
        return comp
