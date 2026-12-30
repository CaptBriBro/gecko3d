"""Derive printable parametric shell and lid from the shared physical layout."""
from math import cos,sin,radians
from copy import deepcopy
from ..cad.geometry import transform
from ..cad.closures import ClosureKernel
from ..cad.rounded_box import RoundedBox as R
from ..domain.mechanical import BoxClosureSettings
from ..cad.enclosure import EnclosureRecipe
from ..cad.parametric import TimelineKernel
from ..cad.model import create
from ..domain.models import Project
from .layout import LayoutService
from .electronics import CircuitService
from ..assembly.ports import PortPlacement, PlacedPort
from .collisions import CollisionService
from ..assembly.keepouts import KeepoutChecker

class EnclosureService:
    def __init__(self,layout: LayoutService | None = None):
        self.layout=layout or LayoutService(CircuitService())

    def generate(self,p:Project):
        if not p.instances: raise ValueError('Inserisci almeno un componente')
        cs={c.id:c for c in p.components};s=p.enclosure;plan=self.layout.plan(p);warnings=[i.message for i in plan.issues]
        mount=plan.mounting_z; warnings.extend(KeepoutChecker().warnings(p,mount,plan.mounting_by_instance)); bx0,by0,bx1,by1=plan.bounds
        extra=p.layout.wire_diameter/2 if any(c.kind=='jumper' and c.status=='planned' for c in plan.connections) else 0
        # A screw column is outside the unexpanded electronics envelope.
        post_d=s.screw_diameter+3
        reserve=post_d+1 if s.lid_style=='screws' else 0
        # Reserve a rectangular clearance envelope entirely inside the rounded cavity.
        ri=max(0,s.corner_radius-s.wall) if s.inner_corner_radius==-1 else s.inner_corner_radius
        margin=s.clearance+extra+reserve+max(0,ri)
        x0,x1,y0,y1=bx0-margin,bx1+margin,by0-margin,by1+margin
        cx,cy=(x0+x1)/2,(y0+y1)/2; iw,il=x1-x0,y1-y0;w,l=iw+2*s.wall,il+2*s.wall
        ro,ri=R.radii(w,l,s.wall,s.corner_radius,s.inner_corner_radius)
        if ri:warnings.append('Il case viene ampliato per conservare l’ingombro rettangolare utile anche agli angoli.')
        h=plan.max_z+s.headroom+(s.lip_height if s.lid_style=='lip' else s.lid+s.lid_clearance if s.lid_style=='recess' else 0)
        if h<=s.floor:raise ValueError('Altezza case insufficiente')
        old={o.get('generated_role'):o for o in p.cad_objects if o.get('generated_group')=='enclosure'}
        body=EnclosureRecipe(p.id,'body','Case · corpo',w,l,h,(cx,cy,0),'#759cb7',corner_radius=ro)
        body.rounded_box('cavity','cut',s.floor,iw,il,h-s.floor+.1,ri,label='Cavità interna')
        lid=EnclosureRecipe(p.id,'lid','Case · coperchio (orientato per stampa)',w,l,s.lid,(cx+w+5,cy,0),'#9bb7cc',corner_radius=ro)
        if s.lid_style=='lip':
            if min(iw,il)<=2*s.lid_clearance:raise ValueError('Incastro più grande della cavità')
            lid.rounded_box('lip','add',s.lid-.01,iw-2*s.lid_clearance,il-2*s.lid_clearance,s.lip_height+.01,max(0,ri-s.lid_clearance),label='Labbro di centraggio')
            warnings.append('Coperchio a labbro: capovolgerlo per il montaggio. Incastro di centraggio, non a scatto; verificare la ritenzione.')
        # Rails begin slightly inside the bottom so they fuse into one print.
        def rail(key,x,y,width,length,top):
            if top-s.floor>.001:
                body.box(key,'add',x-cx,y-cy,s.floor-.01,width,length,top-s.floor+.01,label="Guida integrata")
        carriers=[(c.id,c.bounds) for c in plan.carriers] if plan.grouped else ([('common',plan.board)] if plan.board else [])
        elevated={i.carrier for i in p.instances if i.carrier and i.elevation>0} if plan.grouped else set()
        for key,b in carriers:
            if key in elevated:continue
            rw=min(1.3,(b.xmax-b.xmin)/3)
            for k,x in enumerate((b.xmin+rw/2,b.xmax-rw/2)):
                rail('carrier-'+key+'-'+str(k),x,(b.ymin+b.ymax)/2,rw,b.ymax-b.ymin,b.bottom_z)
        if carriers:warnings.append('Guide integrate dei carrier: verificare saldature e fili inferiori.')
        if s.support>0:
            for i in p.instances:
                if (plan.grouped and (i.carrier or i.elevation>0)) or (not plan.grouped and plan.board):continue
                c=cs[i.component_id];a=radians(i.rotation);rw=min(1.3,c.width/3)
                for k in (-1,1):
                    off=k*(c.width/2-rw/2);rw2,rl=(rw,c.length) if i.rotation in (0,180) else (c.length,rw)
                    rail(f'{i.id}-rail-{k}',i.x+off*cos(a),i.y+off*sin(a),rw2,rl,plan.mounting_by_instance.get(i.id,mount))
            warnings.append('Guide integrate sotto i PCB: verificare pin sporgenti e componenti sul lato inferiore.')
        rails=[]
        if plan.grouped and any(i.elevation>0 for i in p.instances):
            from ..assembly.stack_supports import StackSupports
            rails,errors=StackSupports.plan(p,plan)
            if errors:raise ValueError('Supporti multilivello: '+'; '.join(errors))
            for key,r in rails:
                body.box('stack-'+key,'add',(r[0]+r[3])/2-cx,(r[1]+r[4])/2-cy,r[2],r[3]-r[0],r[4]-r[1],r[5]-r[2],label='Mensola laterale '+key)
            warnings.append('Mensole multilivello collegate alle pareti: verificare resistenza, inserimento schede e supporti di stampa; nessuna colonna attraversa il livello inferiore.')
        if s.retention:
            from ..assembly.retention import BoardRetention
            stops,notes=BoardRetention.plan(p,plan,(x0,y0,x1,y1),rails)
            for key,r in stops:
                body.box('retention-'+key,'add',(r[0]+r[3])/2-cx,(r[1]+r[4])/2-cy,r[2],r[3]-r[0],r[4]-r[1],r[5]-r[2],label='Battuta PCB '+key)
            warnings.extend(notes)
            warnings.append('Battute laterali: limitano lo scorrimento XY, non bloccano il sollevamento Z. Verificare inserimento e ritenzione verticale.')
        if s.lid_style=='screws':
            # Columns are integral with the floor; lid holes are mirrored on assembly.
            for k,(dx,dy) in enumerate(((-1,-1),(-1,1),(1,-1),(1,1))):
                x=dx*(iw/2-post_d/2-.5-ri);y=dy*(il/2-post_d/2-.5-ri)
                body.cylinder(f'post-{k}','add',x,y,s.floor-.01,post_d,h-s.floor+.01,label=f"Colonnina {k+1}")
                depth=min(h-s.floor-.2,max(4,2*s.screw_diameter))
                if depth<=0:raise ValueError('Colonnina troppo corta')
                body.cylinder(f'pilot-{k}','cut',x,y,h-depth,s.screw_diameter*.82,depth+.1,label=f"Foro pilota {k+1}")
                lid.cylinder(f'clearance-{k}','cut',x,y,-.1,s.screw_diameter+.4,s.lid+.2,label=f"Foro vite {k+1}")
            warnings.append('Fori pilota indicativi per viti autofilettanti: verificare diametro e profondità con il fissaggio reale; nessuna filettatura modellata.')
        def opening(key,label,placed):
            center,dims,gap=placed.opening((x0,y0,x1,y1),s.wall,s.clearance)
            if gap>3:warnings.append(f'{label}: distanza dal bordo {gap:.1f} mm, verificare accesso del cavo.')
            z=center[2]-dims[2]/2
            if z<s.floor: warnings.append(f'{label}: apertura vicina al fondo; alzare la porta o ridurre la tolleranza.')
            if z+dims[2]>h:warnings.append(f'{label}: apertura oltre la sommità della parete.')
            edge=(x0,x1,placed.x) if placed.dy else (y0,y1,placed.y)
            if edge[2]-placed.width/2-s.clearance<edge[0] or edge[2]+placed.width/2+s.clearance>edge[1]:warnings.append(f'{label}: apertura vicina a un angolo; verificare la parete.')
            if ro and (abs(placed.x-cx)+dims[0]/2>w/2-ro if placed.dy else abs(placed.y-cy)+dims[1]/2>l/2-ro):raise ValueError(f'{label}: apertura troppo vicina all’angolo arrotondato')
            if s.lid_style=='lip' and z+dims[2]>h-s.lip_height:warnings.append(f'{label}: possibile interferenza con il labbro del coperchio.')
            # A cut which would breach the floor or extend entirely outside is rejected.
            if z<s.floor-.001 or z>=h or z+dims[2]>h+.001:raise ValueError(f'{label}: apertura fuori dalla fascia utile della parete')
            body.box(key,'cut',center[0]-cx,center[1]-cy,z,*dims,label=label[:160])
        for i in p.instances:
            c=cs[i.component_id]
            for index,port in enumerate(c.ports):
                if p.package_mode and port.name in i.internal_ports:continue
                placed=PortPlacement.place(i,c,port,plan.mounting_by_instance.get(i.id,mount))
                opening(f'{i.id}-port-{index}',f'{i.label} {port.name}',placed)
                corridor=placed.access_bounds((x0,y0,x1,y1),s.clearance)
                for other in p.instances:
                    if other.id!=i.id and CollisionService.overlaps(corridor,CollisionService.envelope(other,cs[other.component_id],plan.mounting_by_instance.get(other.id,mount))):
                        warnings.append(f'{i.label} {port.name}: accesso potenzialmente ostruito da {other.label}.')
                if not port.confirmed:warnings.append(f'{i.label} {port.name}: misura porta da verificare.')
        if s.cable_opening:
            a=s.cable_opening; x,y,dx,dy={'front':(cx+a.offset,y0,0,-1),'back':(cx+a.offset,y1,0,1),'left':(x0,cy+a.offset,-1,0),'right':(x1,cy+a.offset,1,0)}[a.side]
            opening('cable','Passacavo',PlacedPort(x,y,a.bottom+a.height/2,dx,dy,a.width,a.height))
        # Rectangular closure recipes share exactly the same geometry as the standalone wizard.
        closure_style=s.lid_style in ('snap','hinge','recess','slide')
        extra_parts=[]
        if closure_style:
            spec=BoxClosureSettings(style=s.lid_style,width=w,length=l,height=h,wall=s.wall,floor=s.floor,lid=s.lid,clearance=s.lid_clearance,beam_length=s.snap_beam_length,beam_thickness=s.snap_beam_thickness,beam_width=s.snap_beam_width,hook_depth=s.snap_hook_depth,pin_diameter=s.hinge_pin_diameter,corner_radius=ro,inner_corner_radius=ri)
            kit,notes=ClosureKernel.generate(spec);warnings.extend(notes)
            # Compare the material removed by closure recesses on the actual case with a clean shell.
            # An opening that consumes a latch or a sliding/recessed seat is rejected.
            baseline=deepcopy(kit[0]['timeline']);steps=baseline['features'][1:];baseline['features']=baseline['features'][:1]
            for i,feature in enumerate(steps):
                f={k:v for k,v in feature.items() if k not in ('id','enabled')}
                if f['kind'].endswith('_cut'):
                    before=TimelineKernel.build(body.timeline).Volume();expected_before=TimelineKernel.build(baseline).Volume()
                baseline['features'].append(feature)
                body.feature('closure-'+str(i),f.pop('kind'),**f)
                if feature['kind'].endswith('_cut'):
                    actual=before-TimelineKernel.build(body.timeline).Volume();expected=expected_before-TimelineKernel.build(baseline).Volume()
                    if abs(actual-expected)>max(.001,expected*.001):raise ValueError('Apertura o supporto interferisce con una sede della chiusura: cambia disposizione o tipo di chiusura')
            lid.timeline['profile']=kit[1]['timeline']['profile'];lid.timeline['height']=kit[1]['timeline']['height']
            for i,feature in enumerate(kit[1]['timeline']['features']):
                f={k:v for k,v in feature.items() if k not in ('id','enabled')};lid.feature('closure-'+str(i),f.pop('kind'),**f)
            for recipe,k in ((body,kit[0]),(lid,kit[1])):
                pose=deepcopy(k['assembly_pose']);pose['position']=[pose['position'][0]+cx,pose['position'][1]+cy,pose['position'][2]]
                recipe.object['assembly_pose']=pose
            # Use generous separated positions for printing; keep base aligned to electronics.
            lid.object['rotation']=kit[1]['rotation'];lid.object['position']=[cx+kit[1]['position'][0],cy,kit[1]['position'][2]]
            if len(kit)==3:
                k=kit[2];pin=EnclosureRecipe(p.id,'pin','Case · perno cerniera',1,1,k['timeline']['height'],(cx+k['position'][0],cy,k['position'][2]),k['color']);pin.timeline=deepcopy(k['timeline']);pin.object['rotation']=k['rotation'];pose=deepcopy(k['assembly_pose']);pose['position'][0]+=cx;pose['position'][1]+=cy;pin.object['assembly_pose']=pose;extra_parts=[pin.finish(old.get('pin'))]
        if 'pin' in old and not extra_parts:
            pinid=old['pin']['id']
            if any(pinid in o.get('cuts',[]) or o.get('split_recipe',{}).get('source_id')==pinid for o in p.cad_objects if o['id']!=pinid):raise ValueError('Il perno ha dipendenze esterne: rimuovile prima di cambiare chiusura')
        objects=[body.finish(old.get('body')),lid.finish(old.get('lid')),*extra_parts]
        if s.seal_width or s.lid_countersink_diameter:
            from ..cad.integrated_seals import cut_groove,countersink_existing
            from uuid import uuid5,NAMESPACE_URL
            if s.lid_countersink_diameter:
                if s.lid_style!='screws':raise ValueError('Svasature ECAD: scegliere coperchio con viti')
                countersink_existing(objects[1],s.lid_countersink_diameter,s.lid_countersink_depth,('Foro vite ',),lambda i:'auto-'+str(uuid5(NAMESPACE_URL,lid.key+'/countersink/'+str(i))))
            if s.seal_width:
                if s.lid_style not in ('flat','screws'):raise ValueError('Guarnizione ECAD: scegliere coperchio piano o con viti')
                seal=cut_groove(s,objects[0],objects[1],w,l,ro,h)
                objects[0]['timeline']['features'][-1]['id']='auto-'+str(uuid5(NAMESPACE_URL,body.key+'/gasket-groove'))
                seal.update(id=str(uuid5(NAMESPACE_URL,f'{p.id}/enclosure/gasket')),generated_group='enclosure',generated_role='gasket',position=[cx+2*(w+5),cy,0])
                seal['assembly_pose']['position']=[cx,cy,h-s.seal_depth]
                seal.pop('mechanical_role',None)
                objects.append(seal)
                warnings.append('Guarnizione a filo in posa nominale, non simulazione di tenuta.')
        if 'gasket' in old:
            old_seal=old['gasket'];gid=old_seal['id']
            if old_seal.get('cuts') or old_seal.get('timeline',{}).get('features'):
                raise ValueError('Guarnizione modificata: rimuovere le lavorazioni manuali prima della rigenerazione')
            if not s.seal_width and any(gid in o.get('cuts',[]) or o.get('split_recipe',{}).get('source_id')==gid for o in p.cad_objects if o['id']!=gid):raise ValueError('Guarnizione con dipendenze esterne')
        if s.seal_width or s.lid_countersink_diameter:
            objects[0]['assembly_pose']={'position':[cx,cy,0],'rotation':[0,0,0]}
            objects[1]['assembly_pose']={'position':[cx,cy,h],'rotation':[0,0,0]}
            posed=[transform(TimelineKernel.build(o['timeline']),{**o,**o['assembly_pose']}) for o in objects]
            if any(a.intersect(b).Volume()>1e-5 for i,a in enumerate(posed) for b in posed[i+1:]):raise ValueError('Interferenza chiusura ECAD nella posa assemblata')
        # Verify the generated recipes before replacing the existing scene.
        shapes=[TimelineKernel.build(o['timeline']) for o in objects]
        dims=[w,l,h+s.lid]
        if closure_style:
            posed=[transform(shape,{**o,**o['assembly_pose']}) for shape,o in zip(shapes,objects)]
            if any(a.intersect(b).Volume()>1e-5 for i,a in enumerate(posed) for b in posed[i+1:]):raise ValueError('Interferenza reale tra i pezzi del case nella posa chiusa')
            if s.lid_style=='slide':
                for dist in (l,.75*l,.5*l,.25*l):
                    if posed[0].intersect(posed[1].translate((0,-dist,0))).Volume()>1e-5:raise ValueError('Interferenza nella corsa del coperchio del case')
            if s.lid_style=='hinge':
                r=s.hinge_pin_diameter/2+s.lid_clearance+1.5;y=cy+l/2+r+s.lid_clearance
                for angle in (-15,-30,-45,-60,-75,-90):
                    m=posed[1].rotate((cx,y,h),(cx+1,y,h),angle)
                    if posed[0].intersect(m).Volume()>1e-5 or posed[2].intersect(m).Volume()>1e-5:raise ValueError('Interferenza nella corsa della cerniera del case')
            import cadquery as cq
            bb=cq.Compound.makeCompound(posed).BoundingBox();dims=[bb.xlen,bb.ylen,bb.zlen]
        # A stable pair of IDs lets external manual boolean references survive regeneration.
        # References are a separate display layer from AssemblyService; no duplicate electronics.
        return {'objects':objects,'printable_ids':[o['id'] for o in objects],'dimensions_mm':[round(v,3) for v in dims],'warnings':warnings+['Controllare antenna, cavi, tolleranze e accessibilità prima della stampa. La rigenerazione ripristina le lavorazioni automatiche e mantiene quelle aggiunte a mano.']}
