"""Shaft clamp and bearing seat recipes, with no material or load assumptions."""
import math
from .mechanisms import MechanismKernel as M
from .shaft import ShaftKernel

class MountingKernel:
    @staticmethod
    def generate(s):
        if s.style=='clamp_hub':
            R=s.width/2; h=s.thickness
            bore_radius=ShaftKernel.radius(s.bore_shape,s.bore,s.bore_clearance,s.bore_key_width,s.bore_key_depth)
            screw_r=s.clamp_screw/2
            # Leave a radial ligament on either side of the clamp screw.
            x=(R+bore_radius)/2
            if x-bore_radius<screw_r+1.5 or R-x<screw_r+1.5 or h/2<screw_r+1.5:
                raise ValueError('Materiale insufficiente per vite trasversale del mozzo')
            if s.clamp_gap/2>=min(s.bore/2-.2,screw_r+1):
                raise ValueError('Taglio del mozzo troppo largo per il foro albero')
            # Cut starts at the shaft centre, continues beyond the outer radius.
            # On a shaped bore the centre must remain in the cavity to avoid a blind slit.
            from ..domain.parametric import ShaftBore
            import cadquery as cq
            f=ShaftBore.model_validate({**ShaftKernel.feature(s),'kind':'shaft_bore','shape':s.bore_shape,'diameter':s.bore,'flat_depth':s.bore_flat_depth,'clearance':s.bore_clearance,'angle':s.bore_angle,'key_width':s.bore_key_width,'key_depth':s.bore_key_depth,'spline_count':s.bore_spline_count})
            tool=ShaftKernel.cutter(f,0,h)
            if not all(tool.isInside(cq.Vector(0,y,h/2),1e-6) for y in (-s.clamp_gap/2,0,s.clamp_gap/2)):
                raise ValueError('La fessura non raggiunge completamente il profilo albero: modifica orientamento o spianatura')
            # Two parallel exterior flats provide planar seats for standard hardware.
            flat_y=math.sqrt(max(0,R*R-(x+screw_r+1)**2))-.2
            if flat_y<max(bore_radius+1.2,s.clamp_gap/2+2):
                raise ValueError('Mozzo troppo piccolo per sedi piane della vite')
            features=[ShaftKernel.feature(s),*[dict(kind='box_cut',x=0,y=sign*(flat_y+R+.2)/2,z=-.1,width=2*R+.4,length=R+.2-flat_y,height=h+.2,label='Piano di appoggio ferramenta') for sign in (-1,1)],dict(kind='box_cut',x=(R+.2)/2,y=0,z=-.1,width=R+.2,length=s.clamp_gap,height=h+.2,label='Fessura di serraggio'),dict(kind='cylinder_cut',axis='y',x=x,y=-R-.1,z=h/2,diameter=s.clamp_screw,height=2*R+.2,label='Foro passante vite di serraggio')]
            body=M.body('Mozzo a morsetto',M.circle(R),h,features)
            body.update(mechanical_role='clamp_hub',color='#5cae9a')
            return [body]
        if s.style!='bearing_mount':raise ValueError('Supporto non disponibile')
        ro=s.bearing_outer/2; ri=s.bearing_inner/2; c=s.bearing_clearance; pocket=ro+c
        # Nominal backing opening is bore + 2 mm. Actual inner-ring OD must be checked.
        opening=ri+1.0; h=s.bearing_height+s.bearing_backing
        if ro-ri<2.5 or pocket+2>min(s.width,s.length)/2 or opening>=ro-1:
            raise ValueError('Quote cuscinetto o pareti insufficienti')
        holes=[]
        for x in (-s.hole_spacing_x/2,s.hole_spacing_x/2):
            for y in (-s.hole_spacing_y/2,s.hole_spacing_y/2):
                hr=s.hole_diameter/2
                if abs(x)+hr+1.2>s.width/2 or abs(y)+hr+1.2>s.length/2 or math.hypot(x,y)<pocket+hr+1.2:
                    raise ValueError('Fori di fissaggio troppo vicini alla sede o al bordo')
                holes.append(M.hole(s.hole_diameter,x,y))
        body=M.body('Supporto cuscinetto con battuta',M.rect(s.width,s.length),h,[dict(kind='cylinder_cut',x=0,y=0,z=s.bearing_backing,diameter=2*pocket,height=s.bearing_height+.1,label='Sede anello esterno'),M.hole(2*opening),*holes])
        ref=M.body('Cuscinetto nominale (riferimento)',M.circle(ro),s.bearing_height,[M.hole(2*ri)],(0,0,s.bearing_backing))
        body.update(mechanical_role='bearing_mount',color='#5cae9a');ref.update(mechanical_role='bearing_reference',color='#b9c9d4',manufacturing_reference=True)
        rows=[body,ref]
        if s.bearing_retainer:
            if s.bearing_retainer<1.5:raise ValueError('Coperchio ritenzione troppo sottile')
            # Outer ring overlap only nominal: check actual bearing outer-ring face.
            lip=ro-1.0
            cap=M.body('Piastra ritenzione cuscinetto',M.rect(s.width,s.length),s.bearing_retainer,[M.hole(2*lip),*holes],(0,0,h))
            cap.update(mechanical_role='bearing_retainer',color='#c6a06b');rows.append(cap)
        return rows
