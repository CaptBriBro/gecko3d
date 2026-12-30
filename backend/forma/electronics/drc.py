"""Independent geometric checks on planned copper and drills."""
from shapely.geometry import Point, LineString, box
from .multilayer import pad_shape, LAYERS

class BoardRules:
    def check(self,board,settings,pads,connections):
        issues=[];features=[];drills=[];s=settings
        def add(code,message):issues.append((code,message,'error'))
        outline=box(board.xmin,board.ymin,board.xmax,board.ymax)
        for p in pads:
            g=pad_shape(p);features.append((p.label,p.net_id,p.layers,g))
            if p.drill:
                d=Point(p.x,p.y).buffer(p.drill/2,quad_segs=32);drills.append((p.label,d))
                if not g.buffer(1e-6).covers(d.buffer(s.min_annular_ring)):add('ANNULAR_RING',p.label+f': corona anulare inferiore a {s.min_annular_ring:.2f} mm.')
        for i,c in enumerate(connections):
            for seg in c.copper:features.append((f'{c.net} / pista {i+1}',c.net_id,[seg.layer],LineString(seg.points).buffer(s.track_width/2,quad_segs=32)))
            for x,y in c.vias:
                name=f'{c.net} / via {x:.2f},{y:.2f}'
                features.append((name,c.net_id,list(LAYERS),Point(x,y).buffer(s.via_diameter/2,quad_segs=32)))
                drills.append((name,Point(x,y).buffer(s.via_drill/2,quad_segs=32)))
                if (s.via_diameter-s.via_drill)/2<s.min_annular_ring-1e-8:add('VIA_RING',name+': corona anulare insufficiente.')
        for i,(name,net,layers,g) in enumerate(features):
            if not outline.buffer(-s.clearance+1e-6).covers(g):add('COPPER_EDGE',name+': distanza dal bordo insufficiente.')
            for other,n,l,h in features[i+1:]:
                if net is not None and net==n:continue
                if set(layers)&set(l) and g.distance(h)<s.clearance-1e-6:add('COPPER_CLEARANCE',name+' / '+other+': distanza rame insufficiente.')
        for i,(name,g) in enumerate(drills):
            if not outline.buffer(-s.clearance+1e-6).covers(g):add('DRILL_EDGE',name+': foro vicino al bordo.')
            for other,h in drills[i+1:]:
                if g.distance(h)<s.min_drill_clearance-1e-6:add('DRILL_CLEARANCE',name+' / '+other+f': distanza fori inferiore a {s.min_drill_clearance:.2f} mm.')
        return issues
