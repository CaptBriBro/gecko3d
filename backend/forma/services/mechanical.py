from ..domain.fastener_kits import GasketFlangeSettings, PortPlugSettings, RetainingFrameSettings
from ..cad.fastener_kits import generate as fastener_kit_generate
from ..domain.accessories import VentGrilleSettings, TubeHolderSettings, SensorBezelSettings
from ..cad.accessories import generate as accessory_generate
from ..domain.xyz_ports import TubeAdapterSettings
from ..cad.xyz_ports import generate as adapter_generate
"""One mechanical command dispatcher, called by API, script and AI proposal engine."""
from ..domain.door_cartridge import DoorCartridgeSettings
from ..cad.door_cartridge import generate as door_generate
from ..domain.nest_connector import NestConnectorSettings
from ..cad.nest_connector import generate as key_generate
from ..domain.outworld import OutworldSettings
from ..cad.outworld import generate as outworld_generate
from ..domain.tower_nest import TowerNestSettings
from ..domain.track import TrackSettings, TrackSupportSettings, TrackVehicleSettings, TrackLayoutSettings
from ..domain.castle import CastleBrickSettings, CastleStructureSettings, CastleLayoutSettings
from ..domain.fit_coupon import FitCouponSettings
from ..domain.terrarium import TerrariumSettings
from ..domain.scenery import ScenerySettings
from ..domain.robot import RobotSettings
from ..cad.tower_nest import generate as tower_generate
from copy import deepcopy
from uuid import uuid5,NAMESPACE_URL
from ..domain.mechanical import FaceRebindSettings,MixedSketchUpdateSettings,SketchUpdateSettings,AdvancedCadSettings,MechanicalResult,JointCommand,GearSettings,DriveSettings,IrisSettings,MotorMountSettings,SplitSettings,BoxClosureSettings
from ..domain.joints import JointRequest
from ..domain.nest import NestSettings
from ..cad.nest import NestKernel
from ..domain.access import HatchSettings,PortalSettings,FastenerSettings,MountHatchSettings,CoupleBoxesSettings,FaceFastenerSettings,FaceHatchSettings,FaceCartridgeSettings,FaceOpeningSettings,FaceGridSettings,FaceJointSettings,FaceUpdateSettings,FaceRemoveSettings,FaceCoupleSettings,FaceCoupleUpdateSettings,FaceCoupleRemoveSettings
from ..cad.access import AccessKernel
from ..cad.mechanisms import MechanismKernel
from ..cad.split import PrintSplitKernel
from ..cad.model import validate
from .joints import JointService
from .history import ProjectFingerprint

def _autonomous_parametric(project, objects, object_id):
    """Reject edits that would bypass a dedicated recipe or assembly owner."""
    target=next((o for o in objects if o['id']==object_id),None)
    if target is None or target['type']!='parametric':
        raise ValueError('Seleziona un corpo parametrico')
    managed=('assembly_instance_id','template_id','generated_group',
             'manufacturing_reference','mechanical_group','reference_kind','cuts','joint_recipes')
    if (any(target.get(k) for k in managed)
        or (project.spatial_dependencies and object_id in project.spatial_dependencies.case_hashes)
        or any(object_id in i.members for i in project.cad_assembly_instances)
        or any(f['kind'].startswith('face_') for f in target['timeline']['features'])
        or any(o.get('split_recipe',{}).get('source_id')==object_id
               or o.get('face_part_recipe',{}).get('host_id')==object_id
               or any(object_id in (r.get('lower_id'),r.get('upper_id'))
                      for r in o.get('joint_recipes',{}).values()) for o in objects)):
        raise ValueError('Richiesto un corpo autonomo senza ricette o riferimenti gestiti')
    return target

def _rebind_prefix(project, objects, object_id, feature_id):
    """Use exactly the geometry immediately before the selected feature."""
    from ..domain.parametric import BodyTimeline, OrientedExtrusion
    target=_autonomous_parametric(project,objects,object_id)
    if any(abs(v-1)>1e-8 for v in target['scale']):
        raise ValueError('Scala non unitaria: applica prima la scala')
    timeline=BodyTimeline.model_validate(target['timeline'])
    for index,f in enumerate(timeline.features):
        if f.id==feature_id:
            if not isinstance(f,OrientedExtrusion) or f.face_reference is None or not f.enabled or f.id.startswith('auto-'):
                raise ValueError('Richiesta estrusione associativa autonoma attiva')
            prefix=deepcopy(target)
            prefix['timeline']['features']=deepcopy(target['timeline']['features'][:index])
            prefix['visible']=True
            return target,index,prefix
    raise ValueError('Lavorazione non trovata')

class MechanicalService:
    def rebind_preview(self,project,object_id,feature_id):
        from ..cad.geometry import build
        _,_,prefix=_rebind_prefix(project,project.cad_objects,object_id,feature_id)
        report=build([prefix])
        if report['errors'] or not report['meshes']:
            raise ValueError('Prefisso timeline non valido: '+'; '.join(report['errors']))
        return report

    def execute(self,project,command):
        # Deterministic identifiers: identical preview and apply, no LLM-specific geometry.
        seed=ProjectFingerprint.state(project)+ProjectFingerprint.encode(command.model_dump(mode='json'))
        stable=lambda label:str(uuid5(NAMESPACE_URL,'forma-mechanical:'+seed+':'+label))
        if isinstance(command,FaceRebindSettings):
            from ..cad.faces import FaceKernel
            from ..cad.parametric import TimelineKernel
            from ..cad.geometry import solid
            base=deepcopy(project.cad_objects)
            target,index,prefix=_rebind_prefix(project,base,command.object_id,command.feature_id)
            shape=TimelineKernel.build(prefix['timeline'])
            reference=FaceKernel.make_reference(shape,target,command.face)
            # Replace only the reference; preserve the feature ID, profile and order.
            target['timeline']['features'][index]['face_reference']=reference.model_dump(mode='json')
            validate(base)
            byid={o['id']:o for o in base};cache={}
            for o in base:
                if o['type']!='line':solid(o,byid,cache)
            return MechanicalResult(objects=base,printable_ids=[command.object_id],warnings=[
                'Riferimento planare sostituito esplicitamente; verificare orientamento U, lavorazioni dipendenti e assemblaggio spaziale.'])
        if isinstance(command,MixedSketchUpdateSettings):
            from ..cad.geometry import solid
            from ..cad.mixed_sketch import solve_mixed
            base=deepcopy(project.cad_objects)
            target=_autonomous_parametric(project,base,command.object_id)
            old=target['timeline']['profile']
            if old['kind']=='polygon' and old.get('constraints'):
                raise ValueError('Rimuovi esplicitamente i vincoli del poligono prima della conversione')
            result=solve_mixed(command.profile)
            target['timeline']['profile']=command.profile.model_dump(mode='json')
            target['timeline']['profile']['entities']=[e.model_dump(mode='json') for e in result.entities]
            target['timeline']['profile']['holes']=[[e.model_dump(mode='json') for e in loop] for loop in result.holes]
            validate(base)
            byid={o['id']:o for o in base};cache={}
            for o in base:
                if o['type']!='line':solid(o,byid,cache)
            return MechanicalResult(objects=base,printable_ids=[command.object_id],warnings=[
                f'Sketch misto: {result.degrees_of_freedom} gradi di libertà locali; verificare eventuali dipendenze spaziali.'])
        if isinstance(command,SketchUpdateSettings):
            from ..cad.geometry import solid
            from ..cad.sketch import solve_polygon
            base=deepcopy(project.cad_objects)
            target=_autonomous_parametric(project,base,command.object_id)
            profile=target['timeline']['profile']
            if profile['kind']!='polygon':raise ValueError('Richiesto profilo poligonale')
            seed=solve_polygon(profile['points'],profile['constraints'])['points'] if profile.get('constraints') else profile['points']
            result=solve_polygon(seed,command.constraints)
            profile['points']=result['points']
            profile['constraints']=[c.model_dump(mode='json') for c in command.constraints]
            validate(base)
            byid={o['id']:o for o in base};cache={}
            for o in base:
                if o['type']!='line':solid(o,byid,cache)
            return MechanicalResult(objects=base,printable_ids=[command.object_id],warnings=[
                f"Sketch: {result['degrees_of_freedom']} gradi di libertà locali; eventuali piani di assemblaggio spaziale richiedono verifica e rigenerazione."])
        if isinstance(command,AdvancedCadSettings):
            from ..cad.geometry import solid
            base=deepcopy(project.cad_objects)
            target=_autonomous_parametric(project,base,command.object_id)
            feature=command.feature.model_dump(mode='json');feature['id']=stable('advanced-feature')
            if command.face is not None:
                from ..cad.faces import FaceKernel
                from ..cad.parametric import TimelineKernel
                if any(abs(v-1)>1e-8 for v in target['scale']):raise ValueError('Scala non unitaria: applica prima la scala')
                shape=TimelineKernel.build(target['timeline'])
                ref=FaceKernel.make_reference(shape,target,command.face)
                feature['face_reference']=ref.model_dump(mode='json')
            target['timeline']['features'].append(feature)
            validate(base)
            byid={o['id']:o for o in base};cache={}
            # Rebuild all solids to catch invalid downstream dependencies before publishing.
            for o in base:
                if o['type']!='line':solid(o,byid,cache)
            if command.feature.kind=='feature_pattern':
                return MechanicalResult(objects=base,printable_ids=[command.object_id],warnings=['Pattern associativo di materiale B-rep; copie complete, non riesecuzione della lavorazione. Nessuna verifica di resistenza.'])
            return MechanicalResult(objects=base,printable_ids=[command.object_id],warnings=[('Riferimento associativo planare conservativo; non è un ID topologico universale.' if command.face is not None else 'Piano locale esplicito, non associativo alla faccia;')+' Nessuna verifica di resistenza.'])
        if isinstance(command,(FaceCoupleSettings,FaceCoupleUpdateSettings,FaceCoupleRemoveSettings)):
            from .face_coupling import FaceCouplingService
            return FaceCouplingService().execute(project,command,stable)
        if isinstance(command,(FaceFastenerSettings,FaceHatchSettings,FaceCartridgeSettings,FaceOpeningSettings,FaceGridSettings,FaceJointSettings,FaceUpdateSettings,FaceRemoveSettings)):
            from .face_attachment import FaceAttachmentService
            return FaceAttachmentService().execute(project,command,stable)
        if isinstance(command,FastenerSettings):
            base=deepcopy(project.cad_objects)
            match=next((o for o in base if o['id']==command.object_id),None)
            if match is None:raise ValueError('Corpo non trovato')
            result=AccessKernel.fastener(match,command,stable('fastener'))
            objects=[result if o['id']==command.object_id else o for o in base];validate(objects)
            return MechanicalResult(objects=objects,printable_ids=[command.object_id],warnings=['Sede su faccia superiore locale, quote ferramenta da verificare. Nessuna filettatura o ritenzione simulata.'])
        if isinstance(command,JointCommand):
            r=JointService().generate(JointRequest(project=project,settings=command.settings),tag=stable('joint'))
            return MechanicalResult(objects=r.objects,printable_ids=[command.settings.lower_id,command.settings.upper_id],warnings=r.warnings,joint_id=r.joint_id)
        notes=[];base=deepcopy(project.cad_objects);modified=[];iris_curve=None;keep_group=None
        if isinstance(command,DriveSettings):
            from ..cad.drives import DriveKernel
            added=DriveKernel.generate(command);notes=DriveKernel.warnings(command)
        elif isinstance(command,GearSettings):
            added=MechanismKernel.gear(command);notes=['Fianchi evolventi discretizzati; radice senza raccordo industriale, verificare accoppiamento, gioco, carichi e resistenza. La coppia è in posa nominale, non validata dinamicamente.']
        elif isinstance(command,MotorMountSettings):
            added=MechanismKernel.mount(command);notes=['Flangia generica a 4 fori: inserire quote reali da datasheet. Nessun modello motore o verifica carichi.']
        elif isinstance(command,IrisSettings):
            if command.replace_group:
                old=[o for o in base if o.get('mechanical_group')==command.replace_group]
                if not old or any(o.get('mechanical_recipe',{}).get('kind')!='iris' or o.get('assembly_instance_id') or o.get('template_id') for o in old):raise ValueError('Gruppo iride non trovato')
                ids={o['id'] for o in old}
                if any(o['id'] not in ids and (ids.intersection(o.get('cuts',[])) or o.get('split_recipe',{}).get('source_id') in ids) for o in base):raise ValueError('Il gruppo ha dipendenze esterne: rimuovile prima della rigenerazione')
                base=[o for o in base if o['id'] not in ids]
            added=MechanismKernel.iris(command);notes=['Iride multicomponente sperimentale: 4 anelli, lamelle su livelli assiali, perni fissi e attuatori separati, asole da traiettoria prescritta. Apertura nominale = foro degli anelli, non apertura minima/massima garantita.','Profilo '+command.blade_profile+': la chiusura dipende dalle quote; nessuna tenuta ottica garantita.','Posa prescritta mediante actuation da 0 a 1: non è un solver del contatto perno/asola; collisioni durante il movimento, trattenimento, inserimento, giochi reali e resistenza non sono validati. Usare perni metallici se necessario; verificare fissaggio e montaggio fisico.']
            from ..cad.iris import IrisKernel
            area=IrisKernel.projected_open_area(added,command.aperture)
            iris_curve=IrisKernel.aperture_curve(added,command)
            if command.servo_linkage:
                from ..cad.iris_drive import IrisDriveKernel
                driver=next(o for o in added if o.get('mechanical_role')=='driver');post=next(f for f in driver['timeline']['features'] if f.get('label')=='Presa esterna attuatore')
                pose=IrisDriveKernel.solve(command,post,command.actuation)
                notes.append(f"Biella {pose['length']:.3f} mm, angolo servo relativo {pose['angle_deg']:.2f}°. Posa imposta, verifica geometrica locale; piastra indipendente, servo nominale: fissaggi reali, ritenzione perni e coppia da verificare.")
            elif command.drive_post_diameter:notes.append('Presa solidale al disco per azionamento esterno; nessun motore, biella o accoppiamento cinematico incluso. Verificare carico e ritenzione.')
            notes.append(f'Area libera proiettata stimata: {area:.1f} mm²; non equivale a diametro utile o tenuta ottica.')
        elif isinstance(command,TubeAdapterSettings):added,notes=adapter_generate(command)
        elif isinstance(command,DoorCartridgeSettings):added,notes=door_generate(command)
        elif isinstance(command,NestConnectorSettings):added,notes=key_generate(command)
        elif isinstance(command,(GasketFlangeSettings,PortPlugSettings,RetainingFrameSettings)):added,notes=fastener_kit_generate(command)
        elif isinstance(command,(VentGrilleSettings,TubeHolderSettings,SensorBezelSettings)):added,notes=accessory_generate(command)
        elif isinstance(command,OutworldSettings):added,notes=outworld_generate(command)
        elif isinstance(command,(RobotSettings,ScenerySettings,TerrariumSettings,FitCouponSettings,TrackSettings,TrackSupportSettings,TrackVehicleSettings,TrackLayoutSettings,CastleBrickSettings,CastleStructureSettings,CastleLayoutSettings)):
            if command.kind.startswith('castle_'):
                from ..cad.castle import generate as track_generate
                from ..cad.castle.styles import resolve_style
                command=resolve_style(command)  # recipe keeps the style's look values (explicit fields unchanged)
                if command.replace_group:keep_group=command.replace_group  # restyle/edit: same group id
            elif command.kind=='robot':
                from ..cad.robot import generate as track_generate
                if command.replace_group:keep_group=command.replace_group
            elif command.kind=='scenery':
                from ..cad.scenery import generate as track_generate
                if command.replace_group:keep_group=command.replace_group
            elif command.kind=='terrarium':
                from ..cad.terrarium import generate as track_generate
                if command.replace_group:keep_group=command.replace_group
            else:
                from ..cad.track import generate as track_generate
            if command.replace_group:
                old=[o for o in base if o.get('mechanical_group')==command.replace_group]
                if not old or any(o.get('type')!='track_part' for o in old):raise ValueError('Gruppo pista non trovato')
                ids={o['id'] for o in old}
                base=[o for o in base if o['id'] not in ids]
            added,notes=track_generate(command)
        elif isinstance(command,TowerNestSettings):added,notes=tower_generate(command)
        elif isinstance(command,NestSettings):added,notes=NestKernel.generate(command)
        elif isinstance(command,BoxClosureSettings):
            from ..cad.closures import ClosureKernel
            if command.replace_group:
                old=[o for o in base if o.get('mechanical_group')==command.replace_group]
                if not old or any(o.get('mechanical_recipe',{}).get('kind')!='box_closure' or o.get('assembly_instance_id') or o.get('template_id') for o in old):raise ValueError('Gruppo chiusura non trovato o vincolato a una classe')
                ids={o['id'] for o in old}
                if any(o['id'] not in ids and (ids.intersection(o.get('cuts',[])) or o.get('split_recipe',{}).get('source_id') in ids) for o in base):raise ValueError('Gruppo con dipendenze esterne')
                base=[o for o in base if o['id'] not in ids]
            added,notes=ClosureKernel.generate(command)
        elif isinstance(command,MountHatchSettings):
            match=next((o for o in base if o['id']==command.object_id),None)
            if match is None:raise ValueError('Piastra non trovata')
            result,added,notes=AccessKernel.mount_hatch(match,command,stable('mount'))
            base=[result if o['id']==command.object_id else o for o in base];modified=[command.object_id]
        elif isinstance(command,HatchSettings):added,notes=AccessKernel.hatch(command)
        elif isinstance(command,CoupleBoxesSettings):
            ids={command.first_id,command.second_id};byid={o['id']:o for o in base}
            if not ids<=byid.keys():raise ValueError('Scatola non trovata')
            if any(o['id'] not in ids and (ids.intersection(o.get('cuts',[])) or o.get('split_recipe',{}).get('source_id') in ids) for o in base):raise ValueError('Scatole con dipendenze esterne')
            bodies,notes=AccessKernel.couple_boxes(byid[command.first_id],byid[command.second_id],command,stable('coupling'))
            changed={o['id']:o for o in bodies};base=[changed.get(o['id'],o) for o in base];modified=[command.first_id,command.second_id];added=[]
        elif isinstance(command,PortalSettings):added,notes=AccessKernel.portal(command)
        elif isinstance(command,SplitSettings):base,added,notes=PrintSplitKernel.plan(base,command)
        else:raise ValueError('Comando meccanico non supportato')
        ids={o['id']:stable('object-'+str(i)) for i,o in enumerate(added)}
        feature_ids={(o['id'],f['id']):stable(f'feature-{i}-{j}') for i,o in enumerate(added) for j,f in enumerate(o.get('timeline',{}).get('features',[]))}
        from ..cad.recipe_cartridge import remap_face_parts
        remap_face_parts(added,ids,feature_ids)
        for i,o in enumerate(added):
            o['id']=ids[o['id']]
            o['mechanical_group']=keep_group or stable('group')
            o['mechanical_recipe']=command.model_dump(mode='json',exclude={'replace_group'})
            for j,f in enumerate(o.get('timeline',{}).get('features',[])):f['id']=stable(f'feature-{i}-{j}')
        from ..cad import progress
        progress.stage(f'Controllo di {len(added)} pezzi generati')
        objects=base+added;validate(objects)
        return MechanicalResult(objects=objects,printable_ids=modified+[o['id'] for o in added if not o.get('manufacturing_reference')],reference_ids=[o['id'] for o in added if o.get('manufacturing_reference')],warnings=notes,iris_curve=iris_curve)
