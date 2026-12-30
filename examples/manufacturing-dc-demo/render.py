"""Render exported SVG assembly maps for review, not physical manufacturing templates."""
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageDraw,ImageFont
import cairosvg
root=Path(__file__).parent
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
try: title=ImageFont.truetype(font,28);small=ImageFont.truetype(font,18)
except OSError: title=small=ImageFont.load_default()
canvas=Image.new('RGB',(1260,690),'white');draw=ImageDraw.Draw(canvas)
draw.text((26,20),'Forma Maker Studio — Mappe di montaggio ST1',font=title,fill='#263e50')
draw.text((26,60),'Partitore ideale · 6 terminali · 1 interruzione · Coordinate zero-based',font=small,fill='#52616e')
for j,side in enumerate(('top','bottom')):
    png=cairosvg.svg2png(url=str(root/f'stripboard-{side}.svg'),output_width=592,background_color='white')
    im=Image.open(BytesIO(png)).convert('RGB');im.thumbnail((592,540));canvas.paste(im,(20+j*630,103))
draw.text((26,657),'Mappe nominali esportate dal backend; non dime in scala e non istruzioni costruttive certificate.',font=small,fill='#52616e')
canvas.save(root/'stripboard-maps.png')
