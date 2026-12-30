"""Atomic oriented machining, shared by GUI, Python and structured AI."""
from copy import deepcopy
from pydantic import TypeAdapter
from ..domain.parametric import Feature
from ..domain.access import FaceFastenerSettings,FaceHatchSettings,FaceCartridgeSettings,FaceOpeningSettings,FaceGridSettings,FaceJointSettings,FaceUpdateSettings,FaceRemoveSettings
from ..domain.mechanical import MechanicalResult
from ..cad.faces import FaceKernel
from ..cad.parametric import TimelineKernel
from ..cad.geometry import solid
from ..cad.model import create,validate

class FaceAttachmentService:
    kinds={'face_fastener','face_hatch','face_opening','face_grid','face_cartridge','face_joint'}
    def execute(self,project,command,stable):
        objects=deepcopy(project.cad_objects);host=next((o for o in objects if o['id']==command.object_id),None)
        if host is None:raise ValueError('Corpo non trovato')
        if isinstance(command,(FaceUpdateSettings,FaceRemoveSettings)):
            if host.get('template_id') or host.get('assembly_instance_id'):raise ValueError('Modifica i parametri tramite la classe')
            if host['type']!='parametric':raise ValueError('Corpo parametrico richiesto')
            features=host['timeline']['features'];old=next((f for f in features if f['id']==command.feature_id and f['kind'] in self.kinds),None)
            if old is None:raise ValueError('Lavorazione su faccia non trovata')
            if host.get('mechanical_group') and old.get('label','').startswith('Cartuccia ricetta '):raise ValueError('Cartuccia appartenente alla ricetta del box: rigenera il gruppo o aggiorna la classe')
            fid=old['id'];kind=old['kind']
            if isinstance(command,FaceRemoveSettings):features.remove(old);new=None
            else:
                allowed=set(TypeAdapter(Feature).validate_python(old).model_dump())-{'id','kind','reference','enabled','label'}
                if not set(command.changes)<=allowed:raise ValueError('Parametro lavorazione non modificabile')
                new=TypeAdapter(Feature).validate_python({**old,**command.changes}).model_dump(mode='json');features[features.index(old)]=new
        else:
            host=FaceKernel.prepare(host);objects=[host if o['id']==host['id'] else o for o in objects]
            shape=TimelineKernel.build(host['timeline']);ref=FaceKernel.make_reference(shape,host,command.face)
            fid=stable('face-feature');kind=command.kind
            new=TypeAdapter(Feature).validate_python({**command.model_dump(mode='json',exclude={'face','object_id'}),'id':fid,'reference':ref.model_dump(mode='json'),'label':{'face_fastener':'Sede orientata','face_hatch':'Sportello su faccia','face_opening':'Apertura orientata','face_grid':'Griglia parametrica','face_cartridge':'Cartuccia su faccia','face_joint':'Giunzione singola'}[kind]}).model_dump(mode='json')
            host['timeline']['features'].append(new)
        # Reuse the part IDs when a hatch changes its dimensions or pose.
        linked=[o for o in objects if o.get('face_part_recipe',{}).get('host_id')==host['id'] and o['face_part_recipe']['feature_id']==fid]
        wanted=({'panel','stop'} if new.get('stop')=='screw' else {'panel'}) if new and kind=='face_hatch' else set()
        if new and kind=='face_cartridge':
            from ..domain.face import cartridge_roles
            wanted=cartridge_roles(new)
        removed={o['id'] for o in linked if o['face_part_recipe']['role'] not in wanted}
        if any(o['id'] not in removed and (removed.intersection(o.get('cuts',[])) or o.get('split_recipe',{}).get('source_id') in removed) for o in objects):raise ValueError('Parti con dipendenze esterne: rimuovile prima')
        objects=[o for o in objects if o['id'] not in removed];linked=[o for o in linked if o['id'] not in removed]
        for role in sorted(wanted-{o['face_part_recipe']['role'] for o in linked}):
            o=create('face_part',name={'panel':'Sportellino collegato','stop':'Fermo collegato','cartridge_frame':'Telaio cartuccia','cartridge_insert':'Inserto cartuccia','cartridge_pin':'Perno cartuccia','cartridge_keeper_left':'Ponte sinistro','cartridge_keeper_right':'Ponte destro'}[role]);o.update(id=stable('face-'+role),face_part_recipe=dict(host_id=host['id'],feature_id=fid,role=role),color={'panel':'#729ac3','stop':'#d3ad6c','cartridge_frame':'#548db8','cartridge_insert':'#e2aa43','cartridge_pin':'#29966b','cartridge_keeper_left':'#7993a6','cartridge_keeper_right':'#7993a6'}[role]);objects.append(o);linked.append(o)
        validate(objects);byid={o['id']:o for o in objects};cache={};ids=[host['id']]+[o['id'] for o in linked]
        # Check all attached hatch parts on this body after changing any feature.
        for o in [host]+[o for o in objects if o.get('face_part_recipe',{}).get('host_id')==host['id']]:
            s=solid(o,byid,cache);TimelineKernel.check(s)
        if any(o.get('face_part_recipe',{}).get('role','').startswith('cartridge_') and o.get('face_part_recipe',{}).get('host_id')==host['id'] for o in objects):
            from itertools import combinations
            from ..cad.access import AccessKernel
            children=[o for o in objects if o.get('face_part_recipe',{}).get('host_id')==host['id']]
            for a,b in combinations(children,2):AccessKernel.free(solid(a,byid,cache),solid(b,byid,cache),'parti montate sullo stesso host')
            # Check against remaining parts of the same generator, e.g. a lid.
            if host.get('mechanical_group'):
                for a in children:
                    for b in objects:
                        if b['id']!=host['id'] and b.get('mechanical_group')==host['mechanical_group']:
                            AccessKernel.free(solid(a,byid,cache),solid(b,byid,cache),'cartuccia e componente del box')
        notes=['Riferimento locale relativo al bounding box e normale piana, ricostruito dal B-rep; se manca o è ambiguo il calcolo fallisce. Non è un identificatore topologico universale.']
        if kind=='face_hatch':notes+=['Pannello e fermo dipendono dalla lavorazione sorgente: aggiornare/rimuovere la ricetta, non spostarli indipendentemente. Verifica della corsa campionata in 9 pose al livello della lavorazione.']
        if kind=='face_cartridge':notes += ['Montaggio associativo, apertura passante alla quota indicata, scasso opzionale e quattro piloti. Perno libero o a baionetta secondo ricetta; ponte imperdibile opzionale con ferramenta da installare: orientamento, tenuta e ritenzione da verificare fisicamente.']
        if kind=='face_grid' and new:
            from ..cad.surface_grid import perforate
            from ..domain.parametric import FaceGridFeature
            f=FaceGridFeature.model_validate(new)
            prefix=deepcopy(host['timeline']);prefix['features']=prefix['features'][:next(i for i,v in enumerate(prefix['features']) if v['id']==fid)]
            _,r=perforate(TimelineKernel.build(prefix),f.reference,f)
            notes += [f"Griglia: {r['holes']} aperture, area aperta {100*r['open_fraction']:.1f}%, volume rimosso {r['removed_mm3']:.2f} mm³ ({100*r['body_fraction']:.1f}% del corpo prima della lavorazione). Non verifica resistenza o tenuta."]
        return MechanicalResult(objects=objects,printable_ids=ids,warnings=notes)
