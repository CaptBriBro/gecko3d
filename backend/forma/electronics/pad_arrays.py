"""Generate editable, deliberately provisional footprint arrays, never guessed pin functions."""
from math import hypot
from ..domain.models import Component,Pin
from ..domain.builder import PadArray
from ..domain.assets import Footprint,FootprintPad

class PadArrayGenerator:
    @staticmethod
    def positions(spec):
        n=spec.count;p=spec.pitch
        if spec.pattern=='single':return [(0,((n-1)/2-i)*p) for i in range(n)]
        if spec.pattern=='dual':
            half=n//2
            return [(-spec.row_spacing/2,((half-1)/2-i)*p) for i in range(half)]+[(spec.row_spacing/2,(i-(half-1)/2)*p) for i in range(half)]
        rows=n//spec.columns
        return [((col-(spec.columns-1)/2)*p,((rows-1)/2-row)*p) for row in range(rows) for col in range(spec.columns)]
    def generate(self,c:Component,spec:PadArray):
        positions=self.positions(spec)
        if c.pins and len(c.pins)!=len(positions):raise ValueError('Numero di pad diverso dai pin esistenti: modificare esplicitamente la lista pin')
        pins=c.pins or [Pin(number=str(i+1),name=str(i+1)) for i in range(spec.count)]
        if any(not p.number.strip() for p in pins):raise ValueError('Ogni pin deve avere un numero')
        updated=[];pads=[]
        layers=['*.Cu','*.Mask'] if spec.kind=='thru_hole' else (['F.Cu','F.Mask','F.Paste'] if spec.side=='front' else ['B.Cu','B.Mask','B.Paste'])
        for p,(x,y) in zip(pins,positions):
            updated.append(p.model_copy(update={'x':x,'y':y,'pad_evidence':None}))
            pads.append(FootprintPad(number=p.number,kind=spec.kind,shape=spec.shape,x=x,y=y,width=spec.width,length=spec.length,drill=[spec.drill] if spec.kind=='thru_hole' else [],layers=layers))
        # Do not silently enlarge the mechanical envelope: pads may extend beyond the body.
        w=max(c.width,max(2*abs(p.x)+p.width for p in pads));l=max(c.length,max(2*abs(p.y)+p.length for p in pads))
        if any(abs(a.x-b.x)<(a.width+b.width)/2 and abs(a.y-b.y)<(a.length+b.length)/2 for i,a in enumerate(pads) for b in pads[i+1:]):raise ValueError('Pad potenzialmente sovrapposti; aumentare il passo o ridurre la dimensione')
        f=Footprint(name=c.name,filename='parametric-builder',width=w,length=l,origin=[0,0],pads=pads,provisional=True,warnings=['Array parametrico provvisorio: verificare numerazione, geometria e fabbricabilità.'])
        return Component.model_validate({**c.model_dump(),'pins':[p.model_dump() for p in updated],'footprint':f.model_dump(),'verified':False})
