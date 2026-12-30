"""Synthetic local references; no provider credentials or network calls."""
from pathlib import Path
import json
from io import BytesIO
from PIL import Image,ImageDraw
import fitz
from forma.services.unified_evidence import EvidenceSelection,collect,tripo_handoff,read_handoff
root=Path(__file__).parent
im=Image.new('RGB',(800,480),'white');d=ImageDraw.Draw(im)
d.rectangle((100,100,700,390),fill='#63835e',outline='#344d32',width=5)
for i in range(6):
    for j in range(3):
        x=155+90*i;y=160+90*j;d.polygon([(x,y-30),(x+30,y),(x,y+30),(x-30,y)],fill='white')
d.line((100,425,700,425),fill='black',width=2);d.text((350,440),'240 mm',fill='black');d.text((100,30),'Reference panel - example only',fill='black');im.save(root/'reference.png')
with fitz.open() as doc:
    for title,lines in [('Selected engineering requirements',['Width 240 mm, height 140 mm.','Wall 4 mm; border 12 mm.','Confirm dimensions before modeling.']),('Excluded reference',['PRIVATE DEMO PAGE - NOT SELECTED'])]:
        p=doc.new_page(width=420,height=300);p.insert_text((32,42),title,fontsize=15)
        for i,line in enumerate(lines):p.insert_text((32,80+25*i),line,fontsize=11)
    doc.save(root/'requirements.pdf')
files=[('reference.png',(root/'reference.png').read_bytes()),('requirements.pdf',(root/'requirements.pdf').read_bytes())];selections=[EvidenceSelection(kind='image'),EvidenceSelection(kind='pdf',pages=[1],render_pages=True)]
r,images=collect(selections,files);assert 'NOT SELECTED' not in str(r);assert len(images)==2
for i,b in enumerate(images): (root/f'evidence-{i+1}.png').write_bytes(b)
(root/'evidence-report.json').write_text(json.dumps(r,indent=2,ensure_ascii=False))
kit=tripo_handoff(files[:1],selections[:1],'demo-local',confirmed=True);(root/'tripo-handoff.zip').write_bytes(kit);assert read_handoff(kit,1)[0]==images[0]
canvas=Image.new('RGB',(1200,690),'#edf1f3');dr=ImageDraw.Draw(canvas);dr.text((32,25),'FORMA / Unified AI Workflow - local evidence preparation',fill='#24384b')
for i,b in enumerate(images):
    src=Image.open(BytesIO(b)).convert('RGB');src.thumbnail((550,510));x=30+i*600;y=95;canvas.paste(src,(x,y));dr.text((x,65),['Normalized image','Selected PDF page 1 (rendered)'][i],fill='#24384b')
dr.text((32,640),'Page 2 excluded. No provider request; local files only. Synthetic inputs.',fill='#24384b');canvas.save(root/'preview.png')
print('2 PNG normalized, 1 PDF page selected, 1 excluded; Tripo kit verified; no network')
