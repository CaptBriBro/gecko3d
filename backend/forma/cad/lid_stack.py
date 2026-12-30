"""Shared stepped top seats, nominal geometry in mm. Vertical drop-in assembly.
Supports both symmetric scalar insets and asymmetric per-side (left, right, bottom, top) insets.
"""
from .rounded_box import RoundedBox as R
from .mechanisms import MechanismKernel as M
from .parametric import TimelineKernel

EPS=.02

def _sides(scalar, custom):
    if custom is None:
        return (scalar, scalar, scalar, scalar)
    return tuple(float(v) for v in custom)

def _add(a, b):
    return tuple(a[i] + b[i] for i in range(4))

def _max_s(a, b):
    return tuple(max(a[i], b[i]) for i in range(4))

class LidStack:
    def __init__(self,s,ro,framed):
        self.s=s; self.ro=ro; self.framed=framed
        self.depth=s.lid if s.lid_recess_depth==-1 else s.lid_recess_depth
        self.z=s.height-self.depth
        self.rim=s.lid_rim; self.g=s.lid_fit_clearance
        self.rim_s=_sides(s.lid_rim, getattr(s,'lid_rim_sides',None))
        self.panel_z=self.z-s.panel_gap-s.panel_thickness if framed else self.z
        self.base=self.panel_z-s.lid_support_thickness
        if self.depth<s.lid or self.base<s.floor+1:raise ValueError('Scasso coperchio: profondità o altezza residua insufficiente')
        if min(self.rim_s)<.8 or self.g<.1:raise ValueError('Scasso coperchio: bordo o gioco insufficiente')
        self.lid_inset=self.rim+self.g
        self.lid_inset_s=_add(self.rim_s,(self.g,self.g,self.g,self.g))
        self.lid_profile=self.profile(self.lid_inset_s)
        self.panel_inset=s.panel_inset
        self.panel_inset_s=_sides(s.panel_inset, getattr(s,'panel_inset_sides',None))
        self.pg=self.g if s.panel_fit_clearance==-1 else s.panel_fit_clearance
        if framed and self.pg<.1:raise ValueError('Gioco laterale pannello insufficiente')
        if framed:
            self.frame_width_s=_sides(s.frame_width, getattr(s,'frame_width_sides',None))
            if min(self.frame_width_s)<2:raise ValueError('Cornice: larghezza minima 2 mm su ogni lato')
            self.open_inset=self.lid_inset+s.frame_width
            self.open_inset_s=_add(self.lid_inset_s,self.frame_width_s)
            self.panel_pocket_s=tuple(v-self.pg for v in self.panel_inset_s)
            side_names=('Sinistra (−X)','Destra (+X)','Basso (−Y)','Alto (+Y)')
            for i in range(4):
                if self.panel_pocket_s[i]<self.lid_inset_s[i]+.8:
                    raise ValueError(f'Cornice ({side_names[i]}): scasso lastra troppo vicino al bordo coperchio; aumenta il rientro lastra su questo lato.')
                if self.open_inset_s[i]-self.panel_inset_s[i]<.8:
                    raise ValueError(f'Cornice ({side_names[i]}): pannello e finestra devono sovrapporsi di almeno 0,8 mm su questo lato.')
            self.panel_profile=self.profile(self.panel_inset_s)
            self.support_inset_s=_max_s(self.open_inset_s,_add(self.panel_inset_s,(s.panel_support_overlap,)*4))
        else:
            self.support_inset_s=_max_s(_add(self.lid_inset_s,(s.panel_support_overlap,)*4),(s.wall+getattr(s,'rim_width',0),)*4)
        self.support_inset_s=_max_s(self.support_inset_s,(s.wall,)*4)
        self.support_inset=max(self.support_inset_s)
        self.profile(self.support_inset_s)

    def dimensions(self,inset):
        ins=_sides(inset,None) if isinstance(inset,(int,float)) else inset
        l_i,r_i,b_i,t_i=ins
        w=self.s.width-l_i-r_i
        l=self.s.length-b_i-t_i
        if min(w,l)<4:raise ValueError('Scasso: apertura o profilo troppo piccolo')
        cx=(l_i-r_i)/2
        cy=(b_i-t_i)/2
        return w,l,max(0,self.ro-min(ins)),cx,cy

    def profile(self,inset):
        w,l,r,cx,cy=self.dimensions(inset)
        return R.profile(w,l,r,cx,cy)

    def feature(self,fs,op,inset,z,h,label):
        w,l,r,cx,cy=self.dimensions(inset)
        R.feature(fs,op,z,w,l,h,r,label,cx,cy)

    def support(self,fs):
        # Add the ledge before partitions/port guides so their top remains intact.
        self.feature(fs,'add',0,self.base,self.s.height-self.base,'Materiale battuta coperchio')
        w,l,r,cx,cy=self.dimensions(self.support_inset_s)
        ri=max(0,self.ro-self.s.wall) if self.s.inner_corner_radius==-1 else self.s.inner_corner_radius
        r=max(r,max(0,ri-(min(self.support_inset_s)-self.s.wall)))
        R.feature(fs,'cut',self.base,w,l,self.s.height-self.base+EPS,r,'Apertura battuta coperchio',cx,cy)

    def pocket(self,fs):
        self.feature(fs,'cut',self.rim_s,self.z,self.depth+EPS,'Scasso superiore coperchio')
        if self.framed:
            self.feature(fs,'cut',self.panel_pocket_s,self.panel_z,self.depth+self.z-self.panel_z+EPS,'Guida incassata pannello')

    def frame(self,lf):
        if self.framed:self.feature(lf,'cut',self.open_inset_s,-EPS,self.s.lid+2*EPS,'Finestra cornice')

    def screw(self,x,y,d):
        margin=d/2+.8
        w,l,r,cx,cy=self.dimensions(self.lid_inset_s)
        if not R.contains(w,l,r,x-cx,y-cy,margin):raise ValueError('Vite fuori dal coperchio incassato')
        if self.framed:
            pw,pl,pr,pcx,pcy=self.dimensions(self.panel_pocket_s)
            if R.contains(pw,pl,pr,x-pcx,y-pcy,-margin):raise ValueError('Vite troppo vicina alla guida pannello')
            ow,ol,orad,ocx,ocy=self.dimensions(self.open_inset_s)
            if R.contains(ow,ol,orad,x-ocx,y-ocy,-margin):raise ValueError('Vite troppo vicina alla finestra cornice')

    def panel(self,slots=()):
        if not self.framed:return None
        s=self.s;pf=[]
        from .access import AccessKernel as A
        raw=TimelineKernel.build(dict(profile=self.panel_profile,height=s.panel_thickness))
        for slot in slots:
            x,y,w,l=slot['x'],slot['y'],slot['width'],slot['length']
            import cadquery as cq
            cutter=cq.Workplane('XY').box(w,l,s.panel_thickness+2*EPS,centered=(True,True,False)).translate((x,y,-EPS)).val()
            if raw.intersect(cutter).Volume()>1e-6:
                A.box(pf,'cut',x,y,-EPS,w,l,s.panel_thickness+2*EPS,'Fessura porticina pannello')
        o=M.body('Pannello intermedio (lastra)',self.panel_profile,s.panel_thickness,pf)
        o.update(mechanical_role='panel',color='#9fc9d9',assembly_pose={'position':[0,0,self.panel_z],'rotation':[0,0,0]})
        return o
