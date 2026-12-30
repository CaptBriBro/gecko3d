"""Local authenticated import/archive; no provider URL is fetched by the web backend."""
from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import Response
from ...services.organic_assets import OrganicArchive, MAX_BYTES
from ...services.organic_placement import OrganicPlacementService

router=APIRouter(tags=['organic'])

def archive(request,project_id):
    request.app.state.services.projects.get(project_id)
    root=request.app.state.settings.organic_data
    if root is None:raise ValueError('Archivio organico non configurato')
    return OrganicArchive(root)

@router.post('/organic/list')
def list_assets(request:Request,project_id:str=Form(...)):
    return archive(request,project_id).list(project_id)

@router.post('/organic/import')
def import_asset(request:Request,project_id:str=Form(...),file:UploadFile=File(...),name:str=Form(...),mm_per_unit:float=Form(...),source:str=Form('local'),stage:str=Form('original'),parent_id:str|None=Form(None)):
    store=archive(request,project_id)
    data=file.file.read(MAX_BYTES+1)
    return store.add(project_id,data,name=name,mm_per_unit=mm_per_unit,source=source,stage=stage,parent_id=parent_id or None)

@router.post('/organic/download')
def download_asset(request:Request,project_id:str=Form(...),asset_id:str=Form(...)):
    ref,data=archive(request,project_id).read(project_id,asset_id)
    return Response(data,media_type='model/gltf-binary',headers={'Content-Disposition':f'attachment; filename="{ref.id}.glb"','Cache-Control':'no-store'})

@router.post('/organic/segment')
def segment_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),method:str=Form('connected'),angle:float=Form(45),regions:int=Form(4),curvature_weight:float=Form(4)):
    from ...services.mesh_segmentation import SegmentOptions,segment_glb
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    derived,report=segment_glb(data,SegmentOptions(method=method,angle=angle,regions=regions,curvature_weight=curvature_weight))
    ref=store.add(project_id,derived,name=(parent.name[:140]+' · '+method),mm_per_unit=parent.mm_per_unit,source='local',stage='segment',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/isolate')
def isolate_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),node:int=Form(...)):
    from ...services.mesh_segmentation import isolate_part
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    if parent.stage!='segment' or parent.source!='local':raise ValueError('Selezionare una segmentazione locale')
    derived,name=isolate_part(data,node)
    return store.add(project_id,derived,name=parent.name[:140]+' · '+name,mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)

@router.post('/organic/parts')
def list_local_parts(request:Request,project_id:str=Form(...),asset_id:str=Form(...)):
    from ...services.mesh_segmentation import describe_parts
    parent,data=archive(request,project_id).read(project_id,asset_id)
    if parent.stage!='segment' or parent.source!='local':return []
    return describe_parts(data)

@router.post('/organic/analyze-mesh')
def analyze_mesh(request:Request,project_id:str=Form(...),asset_id:str=Form(...)):
    from ...services.mesh_editing import analyze_glb
    _,data=archive(request,project_id).read(project_id,asset_id)
    return analyze_glb(data)

@router.post('/organic/cut')
def cut_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),nx:float=Form(0),ny:float=Form(0),nz:float=Form(1),offset:float=Form(0),side:str=Form('positive')):
    from ...services.mesh_editing import CutPlane,cut_glb
    if side not in ('positive','negative'):raise ValueError('Lato del taglio non valido')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    positive,negative,report=cut_glb(data,CutPlane(normal=(nx,ny,nz),offset=offset))
    ref=store.add(project_id,positive if side=='positive' else negative,name=parent.name[:140]+' · '+side,mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)
    return {'asset':ref,'report':report,'side':side}

@router.post('/organic/repair-planar')
def repair_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...)):
    from ...services.mesh_editing import repair_glb
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    derived,report=repair_glb(data)
    ref=store.add(project_id,derived,name=parent.name[:140]+' · chiusura',mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/rig-suggest')
def rig_suggest(request:Request,project_id:str=Form(...),asset_id:str=Form(...),root:int|None=Form(None)):
    from ...services.mesh_rigging import suggest_rig
    _,data=archive(request,project_id).read(project_id,asset_id)
    return suggest_rig(data,root)

@router.post('/organic/rig-pose')
def rig_pose(request:Request,project_id:str=Form(...),asset_id:str=Form(...),recipe_json:str=Form(...),save:bool=Form(False)):
    from ...services.mesh_rigging import RigRecipe,pose_rig
    if len(recipe_json)>200000:raise ValueError('Ricetta troppo grande')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    derived,report=pose_rig(data,RigRecipe.model_validate_json(recipe_json))
    if not save:return Response(derived,media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    ref=store.add(project_id,derived,name=parent.name[:140]+' · rig rigido',mm_per_unit=parent.mm_per_unit,source='local',stage='rig',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/rig-inspect')
def rig_inspect(request:Request,project_id:str=Form(...),asset_id:str=Form(...)):
    from ...services.mesh_rigging import inspect_rig
    _,data=archive(request,project_id).read(project_id,asset_id)
    return inspect_rig(data)

@router.post('/organic/hinge-study')
def hinge_study(request:Request,project_id:str=Form(...),asset_id:str=Form(...),recipe_json:str=Form(...)):
    from ...services.physical_joints import HingeRequest,study_hinge
    if len(recipe_json)>200000:raise ValueError('Ricetta troppo grande')
    parent,data=archive(request,project_id).read(project_id,asset_id)
    return study_hinge(data,parent.mm_per_unit,HingeRequest.model_validate_json(recipe_json))[2]

@router.post('/organic/hinge-export')
def hinge_export(request:Request,project_id:str=Form(...),asset_id:str=Form(...),recipe_json:str=Form(...)):
    from ...services.physical_joints import HingeRequest,export_hinge
    if len(recipe_json)>200000:raise ValueError('Ricetta troppo grande')
    parent,data=archive(request,project_id).read(project_id,asset_id)
    return Response(export_hinge(data,parent.mm_per_unit,HingeRequest.model_validate_json(recipe_json)),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="hinge-kit.zip"','Cache-Control':'no-store'})

@router.post('/organic/hinge-preview')
def hinge_preview(request:Request,project_id:str=Form(...),asset_id:str=Form(...),recipe_json:str=Form(...)):
    from ...services.physical_joints import HingeRequest,preview_hinge
    if len(recipe_json)>200000:raise ValueError('Ricetta troppo grande')
    parent,data=archive(request,project_id).read(project_id,asset_id)
    return Response(preview_hinge(data,parent.mm_per_unit,HingeRequest.model_validate_json(recipe_json)),media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})

@router.post('/organic/shell')
def shell_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),options_json:str=Form(...),save:bool=Form(True),section_mm:float|None=Form(None)):
    from ...services.mesh_shell import ShellOptions,shell_glb
    if len(options_json)>20000:raise ValueError('Ricetta troppo grande')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    derived,report=shell_glb(data,parent.mm_per_unit,ShellOptions.model_validate_json(options_json))
    if section_mm is not None:
        if save:raise ValueError('Sezione disponibile solo in anteprima')
        from ...services.mesh_editing import CutPlane,cut_glb
        _,derived,_=cut_glb(derived,CutPlane(offset=section_mm/parent.mm_per_unit))
    if not save:return Response(derived,media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    ref=store.add(project_id,derived,name=parent.name[:140]+' · guscio',mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/grid')
def grid_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),options_json:str=Form(...),save:bool=Form(False)):
    from ...services.mesh_grid import MeshGridOptions,grid_glb
    if len(options_json)>20000:raise ValueError('Ricetta troppo grande')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    derived,report=grid_glb(data,parent.mm_per_unit,MeshGridOptions.model_validate_json(options_json))
    if not save:return Response(derived,media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    ref=store.add(project_id,derived,name=parent.name[:140]+' · griglia organica',mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/cavity')
def cavity_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),options_json:str=Form(...),save:bool=Form(False),section_mm:float|None=Form(None),section_axis:str=Form('z')):
    from ...services.mesh_cavity import CavityOptions,cavity_glb
    if len(options_json)>50000:raise ValueError('Ricetta troppo grande')
    if section_axis not in ('x','y','z'):raise ValueError('Asse sezione non valido')
    if save and section_mm is not None:raise ValueError('Sezione solo in anteprima')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    derived,report=cavity_glb(data,parent.mm_per_unit,CavityOptions.model_validate_json(options_json))
    if section_mm is not None:
        from ...services.mesh_editing import CutPlane,cut_glb
        _,derived,_=cut_glb(derived,CutPlane(normal={'x':(1,0,0),'y':(0,1,0),'z':(0,0,1)}[section_axis],offset=section_mm/parent.mm_per_unit))
    if not save:return Response(derived,media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    ref=store.add(project_id,derived,name=parent.name[:140]+' · vani',mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/fluidic-kit')
def fluidic_kit(request:Request,project_id:str=Form(...),options_json:str=Form(...),block_json:str|None=Form(None)):
    from ...services.fluidic import FluidRecipe,BlockSpec,export_network
    request.app.state.services.projects.get(project_id)
    if len(options_json)>30000 or (block_json and len(block_json)>3000):raise ValueError('Ricetta troppo grande')
    return Response(export_network(FluidRecipe.model_validate_json(options_json),BlockSpec.model_validate_json(block_json) if block_json else None),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="fluidic-kit.zip"','Cache-Control':'no-store'})

@router.post('/organic/channel')
def channel_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),options_json:str=Form(...),save:bool=Form(False),section_mm:float|None=Form(None),section_axis:str=Form('z')):
    from ...services.fluidic import FluidRecipe,channel_glb
    if len(options_json)>30000:raise ValueError('Ricetta troppo grande')
    if section_axis not in ('x','y','z') or (save and section_mm is not None):raise ValueError('Sezione non valida')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    derived,report=channel_glb(data,parent.mm_per_unit,FluidRecipe.model_validate_json(options_json))
    if section_mm is not None:
        from ...services.mesh_editing import CutPlane,cut_glb
        _,derived,_=cut_glb(derived,CutPlane(normal={'x':(1,0,0),'y':(0,1,0),'z':(0,0,1)}[section_axis],offset=section_mm/parent.mm_per_unit))
    if not save:return Response(derived,media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    ref=store.add(project_id,derived,name=parent.name[:140]+' · canali',mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/advanced-fluid-kit')
def advanced_fluid_kit(request:Request,project_id:str=Form(...),options_json:str=Form(...),kind:str=Form('bend')):
    from ...services.fluidic_advanced import BendRecipe,ReducerRecipe,export_bent_tube,export_reducer
    request.app.state.services.projects.get(project_id)
    if len(options_json)>30000:raise ValueError('Ricetta troppo grande')
    if kind=='bend':data=export_bent_tube(BendRecipe.model_validate_json(options_json))
    elif kind=='reducer':data=export_reducer(ReducerRecipe.model_validate_json(options_json))
    else:raise ValueError('Tipo kit non valido')
    return Response(data,media_type='application/zip',headers={'Content-Disposition':f'attachment; filename="fluidic-{kind}.zip"','Cache-Control':'no-store'})

@router.post('/organic/open-channel')
def open_channel_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),options_json:str=Form(...),save:bool=Form(False),section_mm:float|None=Form(None),section_axis:str=Form('z')):
    from ...services.fluidic_advanced import OpenChannelRecipe,open_channel_glb
    if len(options_json)>30000:raise ValueError('Ricetta troppo grande')
    if section_axis not in ('x','y','z') or (save and section_mm is not None):raise ValueError('Sezione non valida')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    derived,report=open_channel_glb(data,parent.mm_per_unit,OpenChannelRecipe.model_validate_json(options_json))
    if section_mm is not None:
        from ...services.mesh_editing import CutPlane,cut_glb
        _,derived,_=cut_glb(derived,CutPlane(normal={'x':(1,0,0),'y':(0,1,0),'z':(0,0,1)}[section_axis],offset=section_mm/parent.mm_per_unit))
    if not save:return Response(derived,media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    ref=store.add(project_id,derived,name=parent.name[:140]+' · condotto aperto voxel',mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/enclosure')
def enclosure_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),recipe_json:str=Form(...),action:str=Form('study'),snapshot:str=Form(''),confirmed:bool=Form(False)):
    from ...services.organic_enclosure import OrganicEnclosureRequest,study_enclosure,preview_enclosure,apply_enclosure,export_enclosure
    if len(recipe_json.encode('utf-8'))>4_000_000:raise ValueError('Ricetta troppo grande')
    if action not in ('study','preview','apply','export'):raise ValueError('Azione non valida')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    req=OrganicEnclosureRequest.model_validate_json(recipe_json)
    if req.project.id!=project_id:raise ValueError('Progetto della ricetta non corrispondente')
    if action=='study':return study_enclosure(data,parent.mm_per_unit,req)
    if action=='preview':return Response(preview_enclosure(data,parent.mm_per_unit,req),media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    if action=='export':return Response(export_enclosure(data,parent.mm_per_unit,req,snapshot,confirmed),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="organic-enclosure.zip"','Cache-Control':'no-store'})
    derived,report=apply_enclosure(data,parent.mm_per_unit,req,snapshot,confirmed)
    ref=store.add(project_id,derived,name=parent.name[:140]+' · vano ECAD/CAD',mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/cartridge-kit')
def cartridge_kit(request:Request,project_id:str=Form(...),recipe_json:str=Form(...)):
    from ...cad.organic_mounting import CartridgeRecipe,export_cartridge
    request.app.state.services.projects.get(project_id)
    if len(recipe_json.encode('utf-8'))>50000:raise ValueError('Ricetta troppo grande')
    return Response(export_cartridge(CartridgeRecipe.model_validate_json(recipe_json)),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="cartridge.zip"','Cache-Control':'no-store'})

@router.post('/organic/mounting')
def mounting_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),recipe_json:str=Form(...),action:str=Form('study'),snapshot:str=Form(''),confirmed:bool=Form(False)):
    from ...services.organic_mounting import MountingRequest,study_mounting,preview_mounting,apply_mounting,export_mounting
    if len(recipe_json.encode('utf-8'))>4_000_000:raise ValueError('Ricetta troppo grande')
    if action not in ('study','preview','apply','export'):raise ValueError('Azione non valida')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id);req=MountingRequest.model_validate_json(recipe_json)
    if req.electronics and req.electronics.project.id!=project_id:raise ValueError('Progetto elettronico non corrispondente')
    if action=='study':return study_mounting(data,parent.mm_per_unit,req)
    if action=='preview':return Response(preview_mounting(data,parent.mm_per_unit,req),media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    if action=='export':return Response(export_mounting(data,parent.mm_per_unit,req,snapshot,confirmed),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="organic-mounting.zip"','Cache-Control':'no-store'})
    derived,report=apply_mounting(data,parent.mm_per_unit,req,snapshot,confirmed)
    ref=store.add(project_id,derived,name=parent.name[:140]+' · sede cartuccia',mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/closure')
def closure_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),recipe_json:str=Form(...),action:str=Form('study'),snapshot:str=Form(''),confirmed:bool=Form(False)):
    from ...services.organic_closure import ClosureRequest,study_closure,preview_closure,apply_closure,export_closure
    if len(recipe_json.encode('utf-8'))>4_000_000 or action not in ('study','preview','apply','export'):raise ValueError('Ricetta o azione non valida')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id);req=ClosureRequest.model_validate_json(recipe_json)
    if req.mounting.electronics and req.mounting.electronics.project.id!=project_id:raise ValueError('Progetto elettronico non corrispondente')
    if action=='study':return study_closure(data,parent.mm_per_unit,req)
    if action=='preview':return Response(preview_closure(data,parent.mm_per_unit,req),media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    if action=='export':return Response(export_closure(data,parent.mm_per_unit,req,snapshot,confirmed),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="organic-closure.zip"','Cache-Control':'no-store'})
    derived,report=apply_closure(data,parent.mm_per_unit,req,snapshot,confirmed)
    ref=store.add(project_id,derived,name=parent.name[:140]+' · sedi chiusura',mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/retained-panel-kit')
def retained_panel_kit(request:Request,project_id:str=Form(...),recipe_json:str=Form(...)):
    from ...cad.panel_retention import PanelRetentionRecipe,export_retained_panel
    request.app.state.services.projects.get(project_id)
    if len(recipe_json)>50000:raise ValueError('Ricetta troppo grande')
    return Response(export_retained_panel(PanelRetentionRecipe.model_validate_json(recipe_json)),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="retained-panel.zip"','Cache-Control':'no-store'})

@router.post('/organic/hinge-attachment')
def hinge_attachment_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),recipe_json:str=Form(...),action:str=Form('study'),snapshot:str=Form(''),confirmed:bool=Form(False)):
    from ...services.organic_hinge import AnchoredHingeRequest,study_hinge_attachment,preview_hinge_attachment,export_hinge_attachment
    if len(recipe_json.encode('utf-8'))>4_000_000 or action not in ('study','preview','export'):raise ValueError('Ricetta o azione non valida')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id);req=AnchoredHingeRequest.model_validate_json(recipe_json)
    if req.mounting.electronics and req.mounting.electronics.project.id!=project_id:raise ValueError('Progetto elettronico non corrispondente')
    if action=='study':return study_hinge_attachment(data,parent.mm_per_unit,req)
    if action=='preview':return Response(preview_hinge_attachment(data,parent.mm_per_unit,req),media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    return Response(export_hinge_attachment(data,parent.mm_per_unit,req,snapshot,confirmed),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="organic-hinge.zip"','Cache-Control':'no-store'})

@router.post('/organic/seal-insert')
def seal_insert_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),recipe_json:str=Form(...),kind:str=Form('seal'),action:str=Form('study'),snapshot:str=Form(''),confirmed:bool=Form(False)):
    from ...services.organic_seal import SealRequest,study_seal,preview_seal,export_seal
    from ...services.organic_insert import InsertRecipe,study_insert,preview_insert,export_insert
    from ...services.organic_access import AccessRecipe,study_access,preview_access,export_access
    if len(recipe_json.encode('utf-8'))>4_000_000 or action not in ('study','preview','export') or kind not in ('seal','insert','access'):raise ValueError('Ricetta o azione non valida')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    if kind=='seal':
        req=SealRequest.model_validate_json(recipe_json)
        if req.mounting.electronics and req.mounting.electronics.project.id!=project_id:raise ValueError('Progetto elettronico non corrispondente')
        study,preview,export=study_seal,preview_seal,export_seal
    elif kind=='insert':
        req=InsertRecipe.model_validate_json(recipe_json);study,preview,export=study_insert,preview_insert,export_insert
    else:
        req=AccessRecipe.model_validate_json(recipe_json);study,preview,export=study_access,preview_access,export_access
    if action=='study':return study(data,parent.mm_per_unit,req)
    if action=='preview':return Response(preview(data,parent.mm_per_unit,req),media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    return Response(export(data,parent.mm_per_unit,req,snapshot,confirmed),media_type='application/zip',headers={'Content-Disposition':f'attachment; filename="organic-{kind}.zip"','Cache-Control':'no-store'})

@router.post('/organic/ports')
def ports_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),recipe_json:str=Form(...),action:str=Form('study'),snapshot:str=Form(''),confirmed:bool=Form(False)):
    from ...services.organic_ports import PortRequest,study_ports,preview_ports,export_ports
    if len(recipe_json.encode('utf-8'))>4_000_000 or action not in ('study','preview','export'):raise ValueError('Ricetta o azione non valida')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id);req=PortRequest.model_validate_json(recipe_json)
    if req.seal.mounting.electronics and req.seal.mounting.electronics.project.id!=project_id:raise ValueError('Progetto elettronico non corrispondente')
    if action=='study':return study_ports(data,parent.mm_per_unit,req)
    if action=='preview':return Response(preview_ports(data,parent.mm_per_unit,req),media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    return Response(export_ports(data,parent.mm_per_unit,req,snapshot,confirmed),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="organic-ports.zip"','Cache-Control':'no-store'})

@router.post('/organic/lattice')
def lattice_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),options_json:str=Form(...),action:str=Form('preview'),section_mm:float|None=Form(None),section_axis:str=Form('z')):
    from ...services.mesh_lattice import LatticeOptions,lattice_glb,export_lattice
    if len(options_json)>30000:raise ValueError('Ricetta troppo grande')
    if action not in ('study','preview','save','export') or section_axis not in ('x','y','z') or (section_mm is not None and action!='preview'):raise ValueError('Azione o sezione non valida')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id);o=LatticeOptions.model_validate_json(options_json)
    if action=='export':return Response(export_lattice(data,parent.mm_per_unit,o),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="lattice-kit.zip"','Cache-Control':'no-store'})
    derived,report=lattice_glb(data,parent.mm_per_unit,o)
    if action=='study':return report
    if action=='preview':
        if section_mm is not None:
            from ...services.mesh_editing import CutPlane,cut_glb
            _,derived,_=cut_glb(derived,CutPlane(normal={'x':(1,0,0),'y':(0,1,0),'z':(0,0,1)}[section_axis],offset=section_mm/parent.mm_per_unit))
        return Response(derived,media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
    ref=store.add(project_id,derived,name=parent.name[:140]+' · reticolo TPMS',mm_per_unit=parent.mm_per_unit,source='local',stage='processed',parent_id=parent.id)
    return {'asset':ref,'report':report}

@router.post('/organic/manufacturing-analysis')
def manufacturing_analysis_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),options_json:str=Form(...)):
    from ...services.manufacturing_analysis import AnalysisOptions,analyze_manufacturing
    if len(options_json)>30000:raise ValueError('Ricetta troppo grande')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id)
    return analyze_manufacturing(data,parent.mm_per_unit,AnalysisOptions.model_validate_json(options_json))

@router.post('/organic/print-job')
def print_job_local(request:Request,project_id:str=Form(...),asset_id:str=Form(...),options_json:str=Form(...),action:str=Form('study')):
    from ...services.manufacturing_optimization import PrintJobOptions,prepare_print_job,export_print_job
    if len(options_json)>30000 or action not in ('study','export'):raise ValueError('Ricetta o azione non valida')
    store=archive(request,project_id);parent,data=store.read(project_id,asset_id);o=PrintJobOptions.model_validate_json(options_json)
    if action=='study':return prepare_print_job(data,parent.mm_per_unit,o)[1]
    return Response(export_print_job(data,parent.mm_per_unit,o),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="print-job.zip"','Cache-Control':'no-store'})


@router.post('/organic/placements/create')
def placement_create(request:Request,project_id:str=Form(...),asset_id:str=Form(...)):
    project=request.app.state.services.projects.get(project_id)
    return OrganicPlacementService(archive(request,project_id)).create(project,asset_id)

@router.post('/organic/placements/versions')
def placement_versions(request:Request,project_id:str=Form(...),asset_id:str=Form(...)):
    return OrganicPlacementService(archive(request,project_id)).descendants(project_id,asset_id)

@router.post('/organic/placements/switch')
def placement_switch(request:Request,project_id:str=Form(...),placement_id:str=Form(...),asset_id:str=Form(...)):
    project=request.app.state.services.projects.get(project_id)
    return OrganicPlacementService(archive(request,project_id)).switch(project,placement_id,asset_id)
