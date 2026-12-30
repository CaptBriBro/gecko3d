"""Rebuild preview sheets from exported STEP files, retaining real geometry."""
from pathlib import Path
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from raster import render
from matplotlib import font_manager
folder=Path(__file__).parent
regular=font_manager.findfont('DejaVu Sans');bold=font_manager.findfont(font_manager.FontProperties(family='DejaVu Sans',weight='bold'))
colors=['#64c8b3','#9cbce3','#e5b870']
def load(stem):return [cq.importers.importStep(str(f)).val() for f in sorted(folder.glob(stem+'-*.step'))]
def sheet(name,title,subtitle,panels,legend):
    im=Image.new('RGB',(1740,860),'#182731');d=ImageDraw.Draw(im)
    d.text((70,40),title,font=ImageFont.truetype(bold,48),fill='#eaf1f5');d.text((72,103),subtitle,font=ImageFont.truetype(regular,25),fill='#b5c9d6')
    for i,(shapes,caption,az,el,cs) in enumerate(panels):
        x=34+i*566;preview=render(shapes,cs,az,el,1080,1040).resize((540,520),Image.Resampling.LANCZOS);im.paste(preview,(x,174));d.text((x+270,720),caption,font=ImageFont.truetype(regular,24),fill='#eaf1f5',anchor='mt')
    for i,(label,color) in enumerate(legend):d.text((70+i*320,805),label,font=ImageFont.truetype(bold,21),fill=color)
    d.text((1670,805),'Geometria CAD effettiva · quote in mm',font=ImageFont.truetype(regular,18),fill='#b5c9d6',anchor='ra');im.save(folder/name)
sheet('hatch.png','Sportellino su una faccia orientata','Il supporto cambia posa; pannello e fermo seguono la stessa ricetta.',[(load('hatch-closed'),'Parete verticale · chiuso',18,12,colors),(load('hatch-open'),'Parete verticale · aperto',18,12,colors),(load('hatch-tilted'),'Supporto inclinato · aperto',18,-20,colors)],[('Supporto e guide',colors[0]),('Pannello',colors[1]),('Fermo',colors[2])])
shapes=load('machining');assert len(shapes)==3
sheet('machining.png','Sedi e aperture su facce piane','Superfici laterali, oblique e pareti di contenitori esistenti.',[([s],caption,az,el,[colors[i]]) for i,(s,caption,az,el) in enumerate(zip(shapes,['Sede magnete · lato +X','Scasso · piano obliquo','Apertura · parete 4 mm'],[22,45,22],[22,28,30]))],[])
sheet('box.png','Sportellino direttamente sulla scatola','Guide ricavate nel corpo originale, pannello e fermo separati.',[(load('box-closed'),'Scatola · sportello chiuso',18,18,colors),(load('box-open'),'Scatola · sportello aperto',18,18,colors),(load('box-open'),'Vista superiore · accesso al vano',25,48,colors)],[('Scatola e guide',colors[0]),('Pannello',colors[1]),('Fermo',colors[2])])
