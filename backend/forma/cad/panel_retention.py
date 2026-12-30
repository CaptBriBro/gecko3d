"""Screw-down removable clips over a recessed cartridge panel, exact CAD."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import json
import cadquery as cq
from pydantic import Field,model_validator
from .organic_mounting import Strict,CartridgeRecipe,build_cartridge,_box,_cyl,_valid,_overlap

class PanelRetentionRecipe(Strict):
    cartridge:CartridgeRecipe=Field(default_factory=lambda:CartridgeRecipe(frame_opening_mm=(48,25)))
    clip_width_mm:float=Field(default=8,ge=4,le=30)
    clip_thickness_mm:float=Field(default=2,ge=1,le=10)
    overlap_mm:float=Field(default=3,ge=1,le=10)
    pilot_mm:float=Field(default=2,ge=.8,le=8)
    pilot_depth_mm:float=Field(default=1.8,ge=.8,le=15)
    clearance_mm:float=Field(default=2.6,ge=1,le=12)
    screw_offset_mm:float=Field(default=5,ge=2,le=20)
    @model_validator(mode='after')
    def dimensions(self):
        c=self.cartridge
        if not c.frame_opening_mm:raise ValueError('Richiesta cornice con pannello')
        if self.pilot_mm>=self.clearance_mm or self.clip_width_mm<self.clearance_mm+2 or self.pilot_depth_mm>c.lid_mm-.8 or self.screw_offset_mm<self.clearance_mm/2+c.panel_clearance_mm+1:raise ValueError('Quote clip o pilota incompatibili')
        if self.overlap_mm>=c.frame_opening_mm[0]/2:raise ValueError('Sovrapposizione clip eccessiva')
        return self

def build_retained_panel(recipe):
    r=PanelRetentionRecipe.model_validate(recipe.model_dump());c=r.cartridge;kit=build_cartridge(c);top=c.height_mm+c.lid_mm
    xedge=c.frame_opening_mm[0]/2+c.panel_overlap_mm; clips=[];cuts=[];checks=[]
    for sign in (-1,1):
        x=sign*(xedge+r.screw_offset_mm);end=xedge+r.screw_offset_mm+r.clip_width_mm/2;start=xedge-r.overlap_mm
        clip=_box(end-start,r.clip_width_mm,r.clip_thickness_mm,top).translate((sign*(end+start)/2,0,0));seat=_cyl((x,0),r.clearance_mm+2,r.pilot_depth_mm,top-r.pilot_depth_mm)
        if abs(_overlap(seat,kit.lid)-seat.Volume())>1e-6:raise ValueError('Pilota fermapannello non interamente nel telaio')
        if abs(_overlap(clip.translate((0,0,-.1)),kit.lid)+_overlap(clip.translate((0,0,-.1)),kit.panel))<1e-6:raise ValueError('Clip senza appoggio')
        if _overlap(clip,kit.body)>1e-7 or _overlap(clip,kit.lid)>1e-7 or _overlap(clip,kit.panel)>1e-7:raise ValueError('Interferenza clip')
        hole=_cyl((x,0),r.clearance_mm,r.clip_thickness_mm+.1,top-.05);clip=_valid(clip.cut(hole),'Clip')
        if _overlap(clip,kit.panel.translate((0,0,.2)))<=1e-5:raise ValueError('Clip non trattiene traslazione verticale nominale')
        # Check the screw access axis and nominal separation from existing lid screws.
        for p in c.screw_xy_mm:
            if ((p[0]-x)**2+p[1]**2)**.5<(max(c.head_diameter_mm,c.screw_clearance_mm)+r.clearance_mm)/2+1:raise ValueError('Clip interferisce con vite del coperchio')
        cuts.append(_cyl((x,0),r.pilot_mm,r.pilot_depth_mm+.05,top-r.pilot_depth_mm));clips.append(clip);checks.append([x,0])
    kit.lid=_valid(kit.lid.cut(*cuts),'Cornice con piloti')
    for cut in cuts:
        if _overlap(kit.lid,cut)>1e-7:raise ValueError('Pilota ostruito')
    report=dict(recipe=r.model_dump(mode='json'),screw_xy_mm=checks,clips=2,nominal_vertical_panel_blocked=True,hardware_retention_verified=False,extra_height_mm=r.clip_thickness_mm,volumes_mm3={'body':kit.body.Volume(),'lid':kit.lid.Volume(),'panel':kit.panel.Volume(),'clip-left':clips[0].Volume(),'clip-right':clips[1].Volume()},note='Fermapannelli sopra il coperchio, piloti ciechi, viti non incluse; verificata interferenza con sollevamento verticale nominale, non montaggio o resistenza. Aumentare il vano organico se necessario; non integrato automaticamente nella sede dev.8.1.')
    return {'body':kit.body,'lid':kit.lid,'panel':kit.panel,'clip-left':clips[0],'clip-right':clips[1]},report

def export_retained_panel(recipe):
    import trimesh
    parts,report=build_retained_panel(recipe);out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z,TemporaryDirectory() as tmp:
        for name,shape in parts.items():
            for ext in ('step','stl'):
                p=Path(tmp)/f'{name}.{ext}';cq.exporters.export(shape,str(p),tolerance=.025,angularTolerance=.12)
                if ext=='step':
                    back=cq.importers.importStep(str(p)).val();ok=back.isValid() and len(back.Solids())==1;v=back.Volume();tol=1e-5
                else:
                    back=trimesh.load(p,force='mesh');ok=back.is_volume and back.body_count==1;v=float(back.volume);tol=.01
                if not ok or abs(v-shape.Volume())>max(.1,shape.Volume()*tol):raise ValueError('Reimportazione non valida: '+p.name)
                z.write(p,p.name)
        z.writestr('report.json',json.dumps(report,indent=2));z.writestr('README.txt',report['note'])
    return out.getvalue()
