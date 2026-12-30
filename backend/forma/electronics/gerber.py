"""Minimal RS-274X and Excellon writer for the supported padstack subset.
Coordinates translated to a lower-left board origin. No silk or paste layer.
"""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from collections import defaultdict
import json
from .multilayer import pad_shape, LAYERS

class GerberLayer:
    def __init__(self,origin,fmt):
        self.origin=origin;self.fmt=fmt;self.apertures={};self.commands=[];self.current=None
    def coord(self,p):
        return 'X'+str(round((p[0]-self.origin[0])*1e6))+'Y'+str(round((p[1]-self.origin[1])*1e6))
    def aperture(self,diam):
        key=round(diam,6)
        if key not in self.apertures:self.apertures[key]=10+len(self.apertures)
        d=self.apertures[key]
        if self.current!=d:self.commands.append(f'D{d}*');self.current=d
    def flash(self,p,diam):self.aperture(diam);self.commands.append(self.coord(p)+'D03*')
    def stroke(self,pts,diam):
        self.aperture(diam);self.commands.append(self.coord(pts[0])+'D02*');self.commands.extend(self.coord(p)+'D01*' for p in pts[1:])
    def polygon(self,pts):
        self.aperture(.01);self.commands.append('G36*');self.commands.append(self.coord(pts[0])+'D02*');self.commands.extend(self.coord(p)+'D01*' for p in pts[1:]);self.commands.append('G37*')
    def pad(self,p,expansion=0):
        if p.shape=='circle':self.flash((p.x,p.y),p.width+2*expansion)
        else:
            g=pad_shape(p).buffer(expansion,join_style=2) if expansion else pad_shape(p)
            self.polygon(list(g.exterior.coords))
    def text(self):
        if not self.apertures:self.apertures[.01]=10
        return '\n'.join(['G04 Forma Maker Studio prototype*','%FSLAX46Y46*%','%MOMM*%',f'%TF.FileFunction,{self.fmt}*%','%LPD*%','G01*']+[f'%ADD{d}C,{diam:.6f}*%' for diam,d in self.apertures.items()]+self.commands+['M02*',''])

class FabricationWriter:
    def export(self,plan):
        if not plan.fabrication_exportable:raise ValueError('Export PCB bloccato: confermare componenti/footprint e risolvere tutti gli errori DRC/ERC e routing.')
        b=plan.board;s=plan.settings;origin=(b.xmin,b.ymin);layers={l:GerberLayer(origin,'Copper,L'+str(i+1)+(','+'Top' if i==0 else ',Bot')) for i,l in enumerate(LAYERS[:s.pcb_layers])}
        masks={l:GerberLayer(origin,'Soldermask,'+('Top' if l=='F.Cu' else 'Bot')) for l in LAYERS};holes=defaultdict(set)
        for p in plan.pads:
            for l in p.layers:
                if l in layers:layers[l].pad(p);masks[l].pad(p,.05)
            if p.drill:
                holes[p.drill].add((p.x,p.y))
                # Through-hole pads need a bottom mask opening even on a single copper layer.
                if 'B.Cu' not in p.layers:masks['B.Cu'].pad(p,.05)
        for c in plan.connections:
            for t in c.copper:layers[t.layer].stroke(t.points,s.track_width)
            for xy in c.vias:
                for g in layers.values():g.flash(xy,s.via_diameter)
                holes[s.via_drill].add(xy)
        edge=GerberLayer(origin,'Profile,NP');edge.stroke([(b.xmin,b.ymin),(b.xmax,b.ymin),(b.xmax,b.ymax),(b.xmin,b.ymax),(b.xmin,b.ymin)],.05)
        drill=['M48','; Forma prototype - plated through holes','METRIC,TZ']
        groups=sorted(holes.items())
        for i,(diam,_) in enumerate(groups,1):drill.append(f'T{i:02d}C{diam:.6f}')
        drill+=['%','G90','G05']
        for i,(_,pts) in enumerate(groups,1):
            drill.append(f'T{i:02d}');drill.extend(f'X{x-origin[0]:.6f}Y{y-origin[1]:.6f}' for x,y in sorted(pts))
        drill+=['M30','']
        files={'board-F_Cu.gbr':layers['F.Cu'].text(),'board-Edge_Cuts.gbr':edge.text(),'board-F_Mask.gbr':masks['F.Cu'].text(),'board-B_Mask.gbr':masks['B.Cu'].text(),'board-PTH.drl':'\n'.join(drill),'layout.json':plan.model_dump_json(indent=2),'README.txt':'EXPERIMENTAL - inspect in an independent Gerber viewer and validate with your fabricator. No production certification. Rectangular outline, supported circular and rectangular pads only. No paste, silk, slots, NPTH, planes or impedance rules. Vias are tented in the mask. Units mm, lower-left origin.\n'}
        if 'B.Cu' in layers:files['board-B_Cu.gbr']=layers['B.Cu'].text()
        out=BytesIO()
        with ZipFile(out,'w',ZIP_DEFLATED) as z:
            for name,data in files.items():z.writestr(name,data)
        return out.getvalue()
