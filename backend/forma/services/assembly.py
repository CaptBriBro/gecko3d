"""3D reference geometry from the shared physical layout; imported STEP models when available."""
from math import radians
from ..domain.models import Project
from ..cad.model import create
from .electronics import CircuitService
from .cad import CadService
from .layout import LayoutService
from .collisions import CollisionService
from ..assembly.keepouts import KeepoutChecker
from ..assembly.ports import PortPlacement


class AssemblyService:
    def __init__(self, circuits: CircuitService, cad: CadService, layout: LayoutService | None = None, step=None):
        self.circuits=circuits;self.cad=cad;self.layout=layout or LayoutService(circuits);self.step=step;self.collisions=CollisionService()

    def preview(self, project: Project):
        if project.package_poses:
            from .spatial_package import SpatialPackageService
            return SpatialPackageService(self).preview(project)
        cs={c.id:c for c in project.components}
        plan=self.layout.plan(project)
        warnings=[plan.note]+[i.message for i in plan.issues]
        warnings.extend(KeepoutChecker().warnings(project,plan.mounting_z,plan.mounting_by_instance))
        objects=[]; z0=plan.mounting_z; shapes={}; asset_meshes=[];loaded={};fallback=0
        def add(kind,params,xyz,name,color,angle=0):
            obj=create(kind,params,xyz,name);obj['color']=color;obj['rotation'][2]=angle;objects.append(obj)
        def box(w,l,h,x,y,z,name,color,angle=0):
            add('box',{'width':w,'depth':l,'height':h},(x,y,z),name,color,angle)
        if len(project.instances)>32: raise ValueError('Anteprima limitata a 32 istanze.')
        for i in project.instances:
            z0=plan.mounting_by_instance.get(i.id,plan.mounting_z)
            c=cs[i.component_id];a=radians(i.rotation)
            if c.step_model and self.step:
                try:
                    key=(c.step_model.asset_id,c.step_model.rotation)
                    if key not in loaded:loaded[key]=self.step.load(c.step_model)
                    # Revalidate metadata even if the asset is already cached in this request.
                    local=loaded[key];bounds=local.BoundingBox()
                    if any(abs(x-y)>.001 for x,y in zip((bounds.xlen,bounds.ylen,bounds.zlen),(c.step_model.width,c.step_model.length,c.step_model.height))):raise ValueError('Metadati STEP discordanti')
                    shape=self.step.place(local,i,z0);mesh=self.step.mesh(shape,i.id);shapes[i.id]=shape;asset_meshes.append(mesh);continue
                except Exception as e:warnings.append(f'{i.label}: STEP non disponibile ({e}); usato ingombro.')
            fallback+=1
            box(c.width,c.length,c.pcb_thickness,i.x,i.y,z0+c.pcb_thickness/2,i.label+' PCB','#327c58',a)
            objects[-1]['id']=i.id
            if c.height>c.pcb_thickness:
                box(c.width*.55,c.length*.55,c.height-c.pcb_thickness,i.x,i.y,z0+(c.height+c.pcb_thickness)/2,i.label+' ingombro','#303a45',a)
                objects[-1]['id']=f'{i.id}::body'
            for idx,pin in enumerate(c.pins):
                px,py=self.circuits.pin_position(i,pin)
                add('cylinder',{'radius':.55,'height':.2},(px,py,z0+c.pcb_thickness+.1),i.label+' · '+pin.name,'#d7b86c')
                objects[-1]['id']=f'{i.id}::pin:{idx}'
            for idx,p in enumerate(c.ports):
                placed=PortPlacement.place(i,c,p,z0)
                angle=0 if placed.dy else radians(90)
                box(p.width,1.4,p.height,placed.x-placed.dx*.7,placed.y-placed.dy*.7,placed.z,i.label+' '+p.name,'#b7c3ca',angle)
                objects[-1]['id']=f'{i.id}::port:{idx}'
        if plan.board:
            b=plan.board
            box(b.xmax-b.xmin,b.ymax-b.ymin,b.thickness,(b.xmin+b.xmax)/2,(b.ymin+b.ymax)/2,b.bottom_z+b.thickness/2,'Supporto comune','#a68857' if project.method=='perfboard' else '#245b46')
        boards={c.id:c.bounds for c in plan.carriers}
        for c in plan.carriers:
            b=c.bounds
            box(b.xmax-b.xmin,b.ymax-b.ymin,b.thickness,(b.xmin+b.xmax)/2,(b.ymin+b.ymax)/2,b.bottom_z+b.thickness/2,'Carrier '+c.id,'#a68857' if c.method=='perfboard' else '#245b46')
        wires=[]
        for c in plan.connections:
            if c.status!='planned':continue
            points=[list(p) for p in c.points]
            board=boards.get(c.carrier) if c.carrier else plan.board
            if c.kind=='copper' and board:
                z0=board.bottom_z+board.thickness
                for t in c.copper:
                    z=z0+.02 if t.layer=='F.Cu' else board.bottom_z-.02
                    add('line',{'points':[[x,y,z] for x,y in t.points],'display_radius':plan.settings.track_width/2},(0,0,0),c.net+' · '+t.layer,'#f0a36a' if t.layer=='F.Cu' else '#63aef3')
                for x,y in c.vias:
                    add('cylinder',{'radius':plan.settings.via_diameter/2,'height':board.thickness+.12},(x,y,(z0+board.bottom_z)/2),c.net+' · via','#d7bd77')
            else:add('line',{'points':points,'display_radius':plan.settings.wire_diameter/2},(0,0,0),c.net,c.color)
            wires.append({'net':c.net,'points':points,'color':c.color})
        if len(objects)>700: raise ValueError('Anteprima troppo complessa (max 700 oggetti di riferimento).')
        if fallback:warnings.append(f'{fallback} componenti rappresentati con ingombri semplificati.')
        meshes=list(asset_meshes);errors=[]
        for offset in range(0,len(objects),150):
            result=self.cad.mesh(objects[offset:offset+150]);meshes.extend(result['meshes']);errors.extend(result['errors'])
        return {'meshes':meshes,'errors':errors,'warnings':warnings,'circuit':self.circuits.analyze(project),'wires':wires,'method':project.method,'layout':plan.model_dump(mode='json'),'collisions':[c.model_dump(mode='json') for c in self.collisions.check(project,plan.mounting_z,shapes,plan.mounting_by_instance)],'step_instances':list(shapes)}
