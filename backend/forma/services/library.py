"""Library use cases: no HTTP, no frontend calculations."""
from ..domain.models import Component,Pin,Project
from ..electronics.footprints import KiCadFootprintImporter
from ..domain.assets import Footprint,StepReference

class LibraryService:
    def __init__(self,repository,step):self.repository=repository;self.step=step;self.footprints=KiCadFootprintImporter()
    def all(self):return self.repository.all()
    def save(self,component:Component,replace=False):
        if component.step_model:self.step.load(component.step_model)
        return self.repository.save(component,replace)
    def footprint(self,data,filename):return self.footprints.parse(data,filename)
    def import_step(self,data,filename,rotation):return self.step.import_asset(data,filename,rotation)
    def apply_footprint(self,c:Component,f:Footprint):
        pads=[p for p in f.pads if p.number and p.kind!='np_thru_hole']
        by_num={p.number:p for p in pads}
        if len(by_num)!=len(pads):raise ValueError('Pad ripetuti: impossibile associare automaticamente i pin.')
        old={p.number:p for p in c.pins}
        if set(old)-set(by_num):raise ValueError('Pin esistenti senza numero corrispondente: correggere la mappatura nel datasheet.')
        pins=[old[p.number].model_copy(update={'x':p.x,'y':p.y,'pad_evidence':None}) if p.number in old else Pin(number=p.number,name=p.number,x=p.x,y=p.y) for p in pads]
        # Do not shrink existing envelope or guess pin functions from pad number.
        return Component.model_validate({**c.model_dump(),'footprint':f.model_dump(),'pins':[p.model_dump() for p in pins],'width':max(c.width,f.width),'length':max(c.length,f.length),'verified':False})
    def apply_step(self,c:Component,ref:StepReference):
        self.step.load(ref)
        return Component.model_validate({**c.model_dump(),'step_model':ref.model_dump(),'package_recipe':None,'width':max(c.width,ref.width),'length':max(c.length,ref.length),'height':max(c.height,ref.height),'verified':False})
    def add_to_project(self,p:Project,c:Component,replace:bool=False):
        if any(x.id==c.id for x in p.components) and not replace:raise ValueError('Componente già nel progetto')
        if c.step_model:self.step.load(c.step_model)
        # Project validates dangling pin references; no existing net is silently removed.
        return Project.model_validate({**p.model_dump(),'components':[x.model_dump() for x in p.components if x.id!=c.id]+[c.model_dump()]})
