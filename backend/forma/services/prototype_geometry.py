"""Nominal through-hole layout in mm. No manufacturing or electrical certification."""
from bisect import bisect_left, bisect_right
from math import hypot
from itertools import combinations
from ..domain.prototyping import PinPlacement, HoleRef


def rotate(x,y,angle):
    return {0:(x,y),90:(-y,x),180:(-x,-y),270:(y,-x)}[angle]


def axes(board):
    return (board.x_positions or [i*board.pitch for i in range(board.columns)],
            board.y_positions or [i*board.pitch for i in range(board.rows)])


def world(board,x,y,z=0):
    x,y=rotate(x,y,board.rotation)
    return [board.origin[0]+x,board.origin[1]+y,board.origin[2]+z]


def hole_point(board,row,column,side='top'):
    if board.kind=='terminal_block':return world(board,*board.terminal_positions[column])
    x,y=axes(board)
    return world(board,x[column],y[row],0 if side=='top' else -board.thickness)


def bbox(board,rect,z0,z1):
    x0,y0,x1,y1=rect
    points=[world(board,x,y,z) for x in (x0,x1) for y in (y0,y1) for z in (z0,z1)]
    return [min(p[i] for p in points) for i in range(3)]+[max(p[i] for p in points) for i in range(3)]


def intersects(a,b):
    return all(min(a[i+3],b[i+3])-max(a[i],b[i])>1e-8 for i in range(3))


def geometry(project,recipe):
    boards={b.id:b for b in recipe.boards}
    comps={c.id:c for c in project.components}
    instances={i.id:i for i in project.instances}
    generated=[]; issues=[]; bodies=[]; layouts=[]; obstacles=[]
    def issue(code,message,severity='error',**details):
        issues.append(dict(code=code,message=message,severity=severity,**details))
    for b in recipe.boards:
        xs,ys=axes(b); rect=[-b.margin,-b.margin,xs[-1]+b.margin,ys[-1]+b.margin]
        if b.kind=='terminal_block':rect=list(b.terminal_rect)
        box=bbox(b,rect,-b.thickness,b.terminal_height)
        layouts.append(dict(id=b.id,kind=b.kind,x_positions=xs,y_positions=ys,rect=rect,bounds=box,rotation=b.rotation,origin=list(b.origin),**({'terminals': [dict(column=i,position=hole_point(b,0,i),mode=b.terminal_modes[i]) for i in range(b.columns)]} if b.kind=='terminal_block' else {})))
        obstacles.append(('board',b.id,box))
    for m in recipe.mounts:
        start=len(issues); b=boards[m.anchor.board]; xs,ys=axes(b)
        def fail(code,message,**details): issue(code,message,instance_id=m.instance_id,**details)
        i=instances.get(m.instance_id)
        if i is None:
            fail('UNKNOWN_INSTANCE','Istanza inesistente'); continue
        c=comps[i.component_id]; pin_ids={p.number for p in c.pins}
        if not pin_ids:
            fail('NO_FOOTPRINT_PINS','Nessun pin definito'); continue
        if m.source=='footprint':
            fp=c.footprint
            if fp is None:
                fail('NO_FOOTPRINT','Footprint assente'); continue
            pads=[p for p in fp.pads if p.kind!='np_thru_hole']
            if any(p.kind!='thru_hole' or not p.drill for p in pads) or any(p.kind=='np_thru_hole' for p in fp.pads):
                fail('UNSUPPORTED_PAD','Solo THT con fori elettrici; usare un adattatore per SMD o footprint con fori meccanici'); continue
            if {p.number for p in pads}!=pin_ids or len(pads)!=len(pin_ids):
                fail('PAD_PIN_MAPPING','Corrispondenza pad-pin non biunivoca'); continue
            pins={p.number:(p.x,p.y) for p in pads}
            # Imported courtyard/nominal envelope can exceed the component body.
            width,length=max(c.width,fp.width),max(c.length,fp.length)
            if fp.provisional or fp.warnings:
                issue('FOOTPRINT_REVIEW','Verificare origine, ingombri e avvisi del footprint importato','warning',instance_id=m.instance_id)
        else:
            pins={p.number:(p.x,p.y) for p in c.pins}; width,length=c.width,c.length
        if m.anchor_pin not in pins:
            fail('ANCHOR_PIN','Pin di ancoraggio inesistente'); continue
        if len(set(pins.values()))!=len(pins):
            fail('DUPLICATE_PIN_POSITION','Coordinate pin coincidenti: verificare il footprint'); continue
        if m.lead_diameter is None or b.hole_diameter is None:
            issue('LEAD_FIT_UNKNOWN','Diametri terminale/foro non entrambi dichiarati','warning',instance_id=m.instance_id)
        elif m.lead_diameter>b.hole_diameter:
            fail('LEAD_TOO_LARGE','Terminale più largo del foro')
        ax,ay=pins[m.anchor_pin]; hx,hy=xs[m.anchor.column],ys[m.anchor.row]
        def transform(x,y):
            # Bottom view is mirrored in local X before rotation.
            dx,dy=rotate((x-ax)*(-1 if m.side=='bottom' else 1),y-ay,m.rotation)
            return hx+dx,hy+dy
        mapping=[]; used=set()
        for pin,(px,py) in sorted(pins.items()):
            x,y=transform(px,py); t=m.tolerance
            candidates=[(r,k) for r in range(bisect_left(ys,y-t),bisect_right(ys,y+t))
                for k in range(bisect_left(xs,x-t),bisect_right(xs,x+t)) if hypot(xs[k]-x,ys[r]-y)<=t+1e-9]
            if len(candidates)!=1:
                fail('PIN_OFF_GRID' if not candidates else 'AMBIGUOUS_HOLE',f'Pin {pin}: nessun foro univoco entro tolleranza',pin=pin,position=[x,y]); continue
            r,k=candidates[0]
            if (r,k) in used:
                fail('PIN_HOLE_DUPLICATE',f'Più pin nello stesso foro: {pin}'); continue
            used.add((r,k)); mapping.append(PinPlacement(endpoint={'instance_id':i.id,'pin':pin},hole=HoleRef(board=b.id,row=r,column=k)))
        corners=[transform(x,y) for x in (-width/2,width/2) for y in (-length/2,length/2)]
        rect=[min(p[0] for p in corners),min(p[1] for p in corners),max(p[0] for p in corners),max(p[1] for p in corners)]
        if rect[0]<-b.margin-1e-8 or rect[1]<-b.margin-1e-8 or rect[2]>xs[-1]+b.margin+1e-8 or rect[3]>ys[-1]+b.margin+1e-8:
            fail('BODY_OUTSIDE_BOARD','Ingombro componente oltre il bordo nominale')
        z0,z1=(m.standoff,m.standoff+c.height) if m.side=='top' else (-b.thickness-m.standoff-c.height,-b.thickness-m.standoff)
        box=bbox(b,rect,z0,z1)
        bodies.append(dict(instance_id=i.id,label=i.label,board=b.id,side=m.side,rect=rect,bounds=box,rotation=m.rotation,pins=[dict(pin=p.endpoint.pin,row=p.hole.row,column=p.hole.column) for p in mapping]))
        obstacles.append(('body',i.id,box))
        if not any(j['severity']=='error' for j in issues[start:]): generated.extend(mapping)
    for (ta,a,ab),(tb,b,bb) in combinations(obstacles,2):
        if intersects(ab,bb):
            issue('BODY_COLLISION' if ta==tb=='body' else 'BOARD_COLLISION' if ta==tb=='board' else 'BODY_BOARD_COLLISION',f'Interferenza nominale: {a} / {b}',first=a,second=b)
    if len(generated)+len(recipe.placements)>400:
        raise ValueError('Massimo 400 pin fisici complessivi, inclusi i footprint')
    return generated,dict(boards=layouts,bodies=bodies,issues=issues,
        valid=not any(i['severity']=='error' for i in issues),
        unmodeled_instances=sorted(set(instances)-{b['instance_id'] for b in bodies}-{p.endpoint.instance_id for p in recipe.placements if boards[p.hole.board].kind=='terminal_block'}),
        note='Ingombri parallelepipedi nominali; nessun controllo di piegatura terminali, qualità contatti, accessibilità, saldatura o incastri reali. Margini e spessori devono essere misurati.')
