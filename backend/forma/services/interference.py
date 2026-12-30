"""Reusable broad-phase + exact B-rep intersection, in world coordinates."""
from itertools import combinations
from ..domain.interference import Interference,InterferenceReport
from ..cad.geometry import solid
from ..cad.model import validate

class _Box:
    """BoundingBox-like world AABB (xmin..zmax) for the broad phase."""
    def __init__(self, lo, hi):
        self.xmin,self.ymin,self.zmin=map(float,lo);self.xmax,self.ymax,self.zmax=map(float,hi)


class InterferenceService:
    def __init__(self, budget=None, volume_tolerance=1e-6, group_tolerance=.5):
        # group_tolerance (mm³): parts of one generated kit (same mechanical_group: track joints,
        # tenons in their seats) are designed to touch; only real penetration above it is reported
        # budget: exact solid pairs. By default 160, while recipe parts (cached, shared pool) get enough
        # for a full scene: a terrarium has ~3 pairs per part, all of them designed joints.
        self.budget=budget; self.volume_tolerance=volume_tolerance; self.group_tolerance=group_tolerance

    def check(self, objects, focus=None, minimum_clearance=0, shapes_cache=None):
        import math
        if not math.isfinite(minimum_clearance) or not 0<=minimum_clearance<=100:raise ValueError("Gioco minimo da 0 a 100 mm")
        validate(objects)
        report=InterferenceReport(minimum_clearance_mm=minimum_clearance); byid={o['id']:o for o in objects}; cache={} if shapes_cache is None else shapes_cache; bodies=[]
        focus=set(focus) if focus is not None else None
        # Hidden tools, reference electronics and construction curves are not printed solids.
        from ..cad import interference_fast as F
        for o in objects:
            if not o['visible'] or o['type']=='line' or o.get('reference_kind'):continue
            try:
                if F.eligible(o):
                    # recipe part: local B-rep + pose; exact checks are cached per pair and relative pose
                    s=F.local_shape(o);lo,hi=F.world_aabb(o,s)
                    bodies.append((o,None,_Box(lo,hi),s))
                    continue
                s=solid(o,byid,cache)
                if not s.isValid() or not s.Solids():raise ValueError('Solido non valido')
                b=s.BoundingBox();bodies.append((o,s,b,None))
            except Exception:
                report.complete=False;report.skipped.append(o['name'])
        budget=160 if self.budget is None else self.budget;recipe_budget=max(160,4*len(bodies)) if self.budget is None else None;fast=[];slots=[]
        for (a,sa,ba,la),(b,sb,bb,lb) in combinations(bodies,2):
            if focus is not None and not ({a['id'],b['id']}&focus):continue
            # Contact alone is not interference. Tiny overlaps are evaluated exactly.
            gaps=[max(getattr(ba,k+'min'),getattr(bb,k+'min'))-min(getattr(ba,k+'max'),getattr(bb,k+'max')) for k in 'xyz']
            overlapping=all(g<0 for g in gaps)
            if not overlapping and (minimum_clearance==0 or math.hypot(*(max(0,g) for g in gaps))>=minimum_clearance):continue
            prefix=f"{a['name']} ↔ {b['name']}"
            args=dict(first=a['id'],second=b['id'],first_name=a['name'],second_name=b['name'])
            if la is not None and lb is not None:
                same=bool(a.get('mechanical_group')) and a.get('mechanical_group')==b.get('mechanical_group')
                tol=max(self.volume_tolerance,self.group_tolerance) if same else self.volume_tolerance
                cost=len(la.Solids())*len(lb.Solids())
                if cost>(budget if recipe_budget is None else recipe_budget):
                    report.complete=False;report.issues.append(Interference(**args,status='possible',message=prefix+': verifica esatta non completata (limite di calcolo).'));continue
                if recipe_budget is None:budget-=cost
                else:recipe_budget-=cost
                report.tested_pairs+=1
                slots.append(len(report.issues));report.issues.append(None)
                fast.append(((a,b,minimum_clearance,tol),prefix,args,overlapping,tol))
                continue
            sa=sa if sa is not None else solid(a,byid,cache)
            sb=sb if sb is not None else solid(b,byid,cache)
            cost=len(sa.Solids())*len(sb.Solids())
            if cost>budget:
                report.complete=False;report.issues.append(Interference(**args,status='possible',message=prefix+': verifica esatta non completata (limite di calcolo).'));continue
            budget-=cost;report.tested_pairs+=1
            try:
                volume=sum(x.intersect(y).Volume() for x in sa.Solids() for y in sb.Solids()) if overlapping else 0
                if volume>self.volume_tolerance:
                    report.issues.append(Interference(**args,status='intersection',volume_mm3=volume,message=prefix+f': compenetrazione {volume:.6g} mm³.'))
                elif minimum_clearance:
                    distance=min(x.distance(y) for x in sa.Solids() for y in sb.Solids())
                    if distance+1e-8<minimum_clearance:report.issues.append(Interference(**args,status='clearance',distance_mm=distance,message=prefix+f': gioco {distance:.6g} mm < {minimum_clearance:g} mm.'))
            except Exception:
                report.complete=False;report.issues.append(Interference(**args,status='possible',message=prefix+': verifica booleana non riuscita.'))
        if fast:
            self._fast_pairs(report,fast,slots,minimum_clearance)
        report.issues=[i for i in report.issues if i is not None]
        return report

    def _fast_pairs(self, report, fast, slots, minimum_clearance):
        """Exact checks of recipe-part pairs: cached + shared worker pool (see cad.interference_fast)."""
        from ..cad import interference_fast as F, progress
        try:
            results=F.check_pairs([f[0] for f in fast],[f[1] for f in fast])
        except progress.Cancelled:
            raise
        except Exception:
            results=[None]*len(fast)
        for slot,(_,prefix,args,overlapping,tol),r in zip(slots,fast,results):
            if r is None:
                report.complete=False;report.issues[slot]=Interference(**args,status='possible',message=prefix+': verifica booleana non riuscita.');continue
            volume=r['volume'] if overlapping else 0
            if volume>tol:
                report.issues[slot]=Interference(**args,status='intersection',volume_mm3=volume,message=prefix+f': compenetrazione {volume:.6g} mm³.')
            elif minimum_clearance and r.get('distance') is not None and r['distance']+1e-8<minimum_clearance:
                report.issues[slot]=Interference(**args,status='clearance',distance_mm=r['distance'],message=prefix+f': gioco {r["distance"]:.6g} mm < {minimum_clearance:g} mm.')

    def messages(self, objects, focus=None):
        report=self.check(objects,focus)
        return [i.message for i in report.issues]+([] if report.complete else ['Verifica interferenze incompleta; controllare i solidi o riprovare con meno pezzi.'])

    @staticmethod
    def changed(before,after):
        old={o['id']:o for o in before}
        return {o['id'] for o in after if old.get(o['id'])!=o}
