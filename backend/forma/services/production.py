"""Variant-specific assembly review package derived from fresh canonical checks."""
from collections import defaultdict
from hashlib import sha256
from html import escape
from io import BytesIO,StringIO
from math import ceil,dist
from zipfile import ZipFile,ZIP_DEFLATED
import csv,json
from ..domain.production import ProductionRequest
from ..domain.hybrid import HybridRecipe
from ..domain.layout import LayoutReport
from ..domain.prototyping import terminal_mode
from ..electronics.gerber import FabricationWriter
from .hybrid import compile_hybrid
from .hybrid_spatial import plan_spatial
from .prototyping import PrototypeService,UnionFind,intrinsic_groups
from .prototype_geometry import axes,hole_point
from .erc import ERCService


def production_report(request: ProductionRequest):
    req=ProductionRequest.model_validate(request.model_dump());p,r=req.project,req.recipe
    compiled,carriers=compile_hybrid(p,r) if isinstance(r,HybridRecipe) else (r,[])
    physical=PrototypeService().check(p,compiled);g=physical['geometry'];erc=ERCService().check(p)
    spatial=plan_spatial(p,r,req.spatial) if req.spatial is not None else None
    routes={e['index']:e for e in spatial['routes']} if spatial else {}
    boards={b.id:b for b in compiled.boards};layouts={b['id']:b for b in g['boards']};labels={i.id:i.label for i in p.instances}
    net_for={(e.instance_id,e.pin):n.id for n in p.nets for e in n.endpoints};net_names={n.id:n.name for n in p.nets}
    uf=UnionFind();island_nets=defaultdict(set)
    for b in boards.values():
        for group in intrinsic_groups(b):
            for h in group[1:]:uf.join((b.id,*group[0]),(b.id,*h))
    for w in compiled.wires:uf.join(w.first.key(),w.second.key())
    pins=[];assigned=defaultdict(set);pin_locations={}
    for pin in g['pins']:
        k=(pin['instance_id'],pin['pin']);h=(pin['board'],pin['row'],pin['column']);n=net_for.get(k)
        if n is not None:island_nets[uf.root(h)].add(n)
        assigned[k[0]].add(h[0]);pin_locations[k]=h
        pins.append({**pin,'label':labels[k[0]],'net_id':n,'net_name':net_names.get(n,'')})
    report_wires=[]
    for index,w in enumerate(compiled.wires):
        modes=[terminal_mode(boards[h.board],h.column) for h in (w.first,w.second)]
        points=[hole_point(boards[h.board],h.row,h.column,'top' if mode=='plug' else 'bottom') for h,mode in zip((w.first,w.second),modes)]
        lower=dist(*points);route=routes.get(index,{});length=route.get('length_mm') if route.get('status')=='routed' else None
        nets=sorted(island_nets[uf.root(w.first.key())]);cut=ceil((length*(1+req.slack)+2*req.allowance_mm)*10)/10 if length is not None and w.kind!='solder_bridge' and spatial['status']=='complete' else None
        report_wires.append(dict(index=index,kind=w.kind,first=w.first.model_dump(),second=w.second.model_dump(),first_mode=modes[0],second_mode=modes[1],net_ids=nets,net_names=[net_names[n] for n in nets],straight_mm=round(lower,3),path_mm=round(length,3) if length is not None else None,cut_estimate_mm=cut))
    bom=[];comp_by={c.id:c for c in p.components}
    for i in p.instances:
        c=comp_by[i.component_id];missing=[pin.number for pin in c.pins if (i.id,pin.number) not in pin_locations]
        bom.append(dict(instance_id=i.id,label=i.label,component_id=c.id,name=c.name,source=c.source,verified=c.verified,boards=sorted(assigned[i.id]),missing_pins=missing))
    maps=[];cuts=[]
    for b in compiled.boards:
        layout=layouts[b.id];xs,ys=axes(b)
        holes=[dict(row=r,column=c,x=x,y=y) for r,y in enumerate(ys) for c,x in enumerate(xs)] if b.kind!='terminal_block' else [dict(row=0,column=c,x=pos[0],y=pos[1],z=pos[2],mode=b.terminal_modes[c]) for c,pos in enumerate(b.terminal_positions)]
        for row,col in b.cuts:cuts.append(dict(board=b.id,row=row,column=col,next_column=col+1,x=(xs[col]+xs[col+1])/2,y=ys[row]))
        maps.append(dict(id=b.id,kind=next((c['kind'] for c in carriers if c['id']==b.id),b.kind),rect=layout['rect'],holes=holes,native_strips=b.kind=='stripboard' and b.groups is None,groups=intrinsic_groups(b),pins=[q for q in pins if q['board']==b.id],bodies=[q for q in g['bodies'] if q['board']==b.id],cuts=[q for q in cuts if q['board']==b.id]))
    ready=physical['complete'] and g['valid'] and not erc['error_count'] and not any(b['missing_pins'] or not b['boards'] for b in bom) and (spatial is None or spatial['status']=='complete')
    # Unmodeled/manual components are reviewable, not certified mechanically.
    pcb=[dict(id=c['id'],exportable=bool(c['layout']['fabrication_exportable'])) for c in carriers if c['kind']=='pcb']
    grouped=defaultdict(list)
    for item in bom:grouped[item['component_id']].append(item)
    purchase_bom=[dict(component_id=k,name=v[0]['name'],source=v[0]['source'],verified=v[0]['verified'],quantity=len(v),references=[x['label'] for x in v]) for k,v in sorted(grouped.items())]
    materials=[dict(kind='board',description=b['id']+' / '+b['kind'],quantity=1,unit='pz',note=f"{b['rect'][2]-b['rect'][0]:.2f} × {b['rect'][3]-b['rect'][1]:.2f} mm (ingombro XY nominale)") for b in maps]
    grouped_wires=defaultdict(int)
    for w in report_wires:grouped_wires[(w['kind'],w['cut_estimate_mm'] if ready else None)]+=1
    for (kind,length),quantity in sorted(grouped_wires.items(),key=lambda x:(x[0][0],x[0][1] or 0)):
        materials.append(dict(kind=kind,description=kind,quantity=quantity,unit='ponti' if kind=='solder_bridge' else 'pz',note=f'{length:g} mm stimati per pezzo; verificare terminazioni' if length is not None else 'Lunghezza di taglio non determinata; verificare materiali e terminazioni'))
    return dict(project_name=p.name,snapshot=sha256(json.dumps(req.model_dump(mode='json'),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest(),ready_for_review=ready,bom=bom,purchase_bom=purchase_bom,materials=materials,boards=maps,wires=report_wires,cuts=cuts,pcb=pcb,physical=physical,erc=erc,spatial_status=spatial['status'] if spatial else None,spatial_diagnostics=spatial['diagnostics'] if spatial else [],carriers=carriers,steps=['Confrontare ogni pinout e contatto con datasheet e basette reali; circuito disalimentato.','Preparare le basette e verificare ogni taglio prima di montare i componenti.','Montare i componenti e collegare i terminali numerati; lato inferiore specchiato lungo X.','Verificare continuità, corti, polarità, isolamento, accessibilità e dimensioni prima di alimentare.','Verificare i Gerber in un visualizzatore indipendente e con il produttore.'],note='Pacchetto di revisione, non certificazione produttiva. Lunghezze rettilinee non sono tagli; stime di taglio solo da studio spaziale completo, con riserva e terminazioni dichiarate. Ponti di stagno esclusi dal taglio filo. Mappe schematiche, non dime in scala.')


def csv_text(headers,rows):
    def safe(v):
        # Protect spreadsheet formula evaluation in free-form user fields.
        if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')):return "'"+v
        return v
    buf=StringIO(newline='');w=csv.writer(buf);w.writerow(headers)
    for row in rows:w.writerow([safe(v) for v in row])
    return buf.getvalue()


def board_svg(board,wires,side):
    x0,y0,x1,y1=board['rect'];w=x1-x0;h=y1-y0
    def px(x):return x0+x1-x if side=='bottom' else x
    def t(s):return escape(str(s),quote=True)
    holes={(q['row'],q['column']):q for q in board['holes']}
    size=max(.7,min(w,h)/18);dot=min(.35,size/3)
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0-2} {y0-4*size} {w+4} {h+7*size}">',f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="#f0e2c6" stroke="#75644c" stroke-width="0.2"/>',f'<text x="{x0}" y="{y0-2*size}" font-size="{size}">{t(board["id"])} — {side} ({"specchio X" if side=="bottom" else "vista superiore"})</text>']
    if board['native_strips'] and side=='bottom':
        for group in board['groups']:
            if len(group)<2:continue
            pts=' '.join(f'{px(holes[tuple(k)]["x"])},{holes[tuple(k)]["y"]}' for k in group)
            parts.append(f'<polyline points="{pts}" fill="none" stroke="#b18444" stroke-width="{dot*3}"/>')
    if board['kind'] not in ('pcb','module'):
        for q in board['holes']:
            if q['row']==0:parts.append(f'<text x="{px(q["x"])}" y="{y0-.5*size}" text-anchor="middle" font-size="{size*.65}">{q["column"]}</text>')
            if q['column']==0:parts.append(f'<text x="{x0-.45*size}" y="{q["y"]+size*.22}" text-anchor="end" font-size="{size*.65}">{q["row"]}</text>')
    for q in board['holes']:
        parts.append(f'<circle cx="{px(q["x"])}" cy="{q["y"]}" r="{dot}" fill="#56616c"><title>R{q["row"]} C{q["column"]}</title></circle>')
    for b in board['bodies']:
        if b['side']!=side:continue
        a,c,d,e=b['rect'];parts.append(f'<rect x="{min(px(a),px(d))}" y="{c}" width="{d-a}" height="{e-c}" fill="#80a6ca" fill-opacity="0.55" stroke="#335b7c" stroke-width="0.15"/><title>{t(b["label"])}</title>')
    for q in board['pins']:
        pos=holes[q['row'],q['column']];x=px(pos['x']);y=pos['y'];parts.append(f'<circle cx="{x}" cy="{y}" r="{dot*1.6}" fill="#ce8b24"/><text x="{x+dot}" y="{y-dot}" font-size="{size*.65}">{t(q["label"]+":"+q["pin"])}</text>')
    if side=='bottom':
        for c in board['cuts']:
            x=px(c['x']);y=c['y'];parts.append(f'<path d="M{x-dot} {y-dot*2}L{x+dot} {y+dot*2}M{x-dot} {y+dot*2}L{x+dot} {y-dot*2}" stroke="#b52d36" stroke-width="0.25"/>')
    for wire in wires:
        local=[]
        for end in ('first','second'):
            h=wire[end];mode=wire[end+'_mode']
            if h['board']!=board['id']:continue
            q=holes[h['row'],h['column']];expected=('bottom' if q.get('z',-1)<0 else 'top') if 'mode' in q else 'top' if mode=='plug' else 'bottom'
            if expected!=side:continue
            x,y=px(q['x']),q['y'];local.append((x,y));parts.append(f'<circle cx="{x}" cy="{y}" r="{dot*2}" fill="none" stroke="#2b8062" stroke-width="0.2"/><text x="{x+dot}" y="{y+size}" font-size="{size*.65}" fill="#215e49">W{wire["index"]+1}</text>')
        if len(local)==2:
            (a,b),(c,d)=local;parts.append(f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" stroke="#2b8062" stroke-width="0.2" stroke-dasharray="0.5 0.3"/>')
    parts.append(f'<text x="{x0}" y="{y1+2*size}" font-size="{size*.7}">R/C zero-based · W = filo · mappa nominale</text></svg>');return ''.join(parts)


def export_production(req):
    report=production_report(req);out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        z.writestr('report.json',json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False));z.writestr('recipe.json',req.recipe.model_dump_json(indent=2))
        z.writestr('README.txt',('PIANO PER REVISIONE' if report['ready_for_review'] else 'INCOMPLETO - NON MONTARE')+'\n'+report['note']+'\n'+'\n'.join(report['steps']))
        z.writestr('bom.csv',csv_text(['instance_id','label','component','source','verified','boards','missing_pins'],[(b['instance_id'],b['label'],b['name'],b['source'],b['verified'],';'.join(b['boards']),';'.join(b['missing_pins'])) for b in report['bom']]))
        z.writestr('purchase-bom.csv',csv_text(['component_id','component','source','verified','quantity','references'],[(b['component_id'],b['name'],b['source'],b['verified'],b['quantity'],';'.join(b['references'])) for b in report['purchase_bom']]))
        z.writestr('materials.csv',csv_text(['kind','description','quantity','unit','note'],[tuple(b[k] for k in ('kind','description','quantity','unit','note')) for b in report['materials']]))
        z.writestr('pinmap.csv',csv_text(['instance_id','label','pin','board','row','column','net_id','net_name'],[tuple(pin[k] for k in ('instance_id','label','pin','board','row','column','net_id','net_name')) for b in report['boards'] for pin in b['pins']]))
        z.writestr('wires.csv',csv_text(['wire','kind','from','to','from_mode','to_mode','net_ids','straight_mm','path_mm','cut_estimate_mm'],[(w['index']+1,w['kind'],f"{w['first']['board']}:{w['first']['row']}:{w['first']['column']}",f"{w['second']['board']}:{w['second']['row']}:{w['second']['column']}",w['first_mode'],w['second_mode'],';'.join(w['net_ids']),w['straight_mm'],w['path_mm'],w['cut_estimate_mm'] if report['ready_for_review'] else None) for w in report['wires']]))
        z.writestr('cuts.csv',csv_text(['board','row','column','next_column','x_mm','y_mm'],[tuple(c[k] for k in ('board','row','column','next_column','x','y')) for c in report['cuts']]))
        for b in report['boards']:
            for side in ('top','bottom'):z.writestr(f'maps/{b["id"]}-{side}.svg',board_svg(b,report['wires'],side))
        # Gerber exported only for a valid variant and a fresh exportable local PCB plan.
        if report['ready_for_review']:
            for c in report['carriers']:
                if c['kind']=='pcb' and c['layout']['fabrication_exportable']:
                    z.writestr(f'pcb/{c["id"]}.zip',FabricationWriter().export(LayoutReport.model_validate(c['layout'])))
    return out.getvalue()
