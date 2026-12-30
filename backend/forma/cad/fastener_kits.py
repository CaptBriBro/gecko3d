"""Reusable exact timeline solids. Gasket is nominal, uncompressed geometry."""
from .access import AccessKernel as A
from .mechanisms import MechanismKernel as M
from .rounded_box import RoundedBox as R
from ..domain.fastener_kits import GasketFlangeSettings, PortPlugSettings, RetainingFrameSettings
EPS=.02
WEB=.8

def part(name,role,profile,h,fs,pos=(0,0,0),color='#548db8'):
    row=M.body(name,profile,h,fs,pos)
    row.update(mechanical_role=role,color=color,assembly_pose={'position':list(pos),'rotation':[0,0,0]})
    sh=A.shape(row)
    if not sh.isValid() or len(sh.Solids())!=1:raise ValueError('Solido chiusura non valido')
    return row

def generate(s):
    fs=[]
    if isinstance(s,GasketFlangeSettings):
        w,l,t,r=s.width,s.length,s.thickness,s.corner_radius
        # All contours are inward offsets of the outer rounded rectangle.
        def contour(offset):return w-2*offset,l-2*offset,max(0,r-offset)
        mid=s.rim/2;go=mid-s.groove_width/2;gi=mid+s.groove_width/2
        if min(go,s.rim-gi,t-s.groove_depth)>=WEB and s.groove_width-2*s.clearance>=WEB and s.gasket_height>=s.groove_depth and min(w,l)-2*s.rim>=2*WEB:
            pass
        else:raise ValueError('Guarnizione: bordo, appoggio, profondità o sezione insufficiente')
        # Cut recess disk, restore inner island from the recess floor, then cut central opening.
        R.feature(fs,'cut',t-s.groove_depth,*contour(go)[:2],s.groove_depth+EPS,contour(go)[2],'Scasso esterno')
        R.feature(fs,'add',t-s.groove_depth-EPS,*contour(gi)[:2],s.groove_depth+EPS,contour(gi)[2],'Battuta interna')
        R.feature(fs,'cut',-EPS,*contour(s.rim)[:2],t+2*EPS,contour(s.rim)[2],'Apertura flangia')
        a=part('Flangia con sede guarnizione','gasket_flange',R.profile(w,l,r),t,fs)
        go2=go+s.clearance;gi2=gi-s.clearance;gw,gl,gr=contour(go2);iw,il,ir=contour(gi2)
        gf=[];R.feature(gf,'cut',-EPS,iw,il,s.gasket_height+2*EPS,ir,'Cavità guarnizione')
        b=part('Guarnizione nominale','gasket',R.profile(gw,gl,gr),s.gasket_height,gf,(0,0,t-s.groove_depth),'#29966b')
        A.free(A.shape(a),A.shape(b),'guarnizione e sede')
        return [a,b],[f'Sporgenza nominale {s.gasket_height-s.groove_depth:.2f} mm. Guarnizione non compressa; materiale, compressione e tenuta da validare. Flangia autonoma, non ancora applicata ai box.']
    if isinstance(s,PortPlugSettings):
        d=s.diameter-2*s.clearance;outer=s.diameter+2*s.flange_margin;t=s.flange_thickness;z=s.insert_depth
        if d<2*WEB or s.grip_width+2*WEB>outer:raise ValueError('Tappo: innesto o presa incompatibile')
        A.cyl(fs,'add',0,0,z,outer,t,'Flangia arresto')
        if s.grip_height:
            # Rectangular grip, all corners inside circular flange.
            gl=min(3.,s.grip_width/2)
            if (s.grip_width**2+gl**2)**.5/2+WEB>outer/2:raise ValueError('Presa oltre flangia')
            A.box(fs,'add',0,0,z+t,s.grip_width,gl,s.grip_height,'Presa manuale')
        return [part('Tappo cieco circolare','port_plug',M.circle(d/2),z,fs,color='#d6a044')],['Innesto nominale con gioco radiale, non autobloccante e non stagno. Verificare ritenzione e materiale.']
    if isinstance(s,RetainingFrameSettings):
        w,l,t,iw,il=s.width,s.length,s.thickness,s.opening_width,s.opening_length
        if min(w-iw,l-il)<2*WEB:raise ValueError('Cornice: bordo insufficiente')
        A.box(fs,'cut',0,0,-EPS,iw,il,t+2*EPS,'Apertura cornice')
        if s.mount_diameter:
            d=s.mount_diameter;r=d/2;inset=s.mount_inset
            if inset<r+WEB or min(w,l)/2-inset<r+WEB:raise ValueError('Cornice: fori troppo vicini al bordo o fra loro')
            x=w/2-inset;y=l/2-inset
            if (max(0,x-iw/2)**2+max(0,y-il/2)**2)**.5<r+WEB:raise ValueError('Cornice: fori troppo vicini all’apertura')
            for i in (-1,1):
                for j in (-1,1):A.cyl(fs,'cut',i*x,j*y,-EPS,d,t+2*EPS,'Foro di ritenzione')
        return [part('Cornice di ritenzione','retaining_frame',M.rect(w,l),t,fs)],['Cornice autonoma con quattro fori opzionali. Rete, viti, supporto e resistenza non inclusi; verificare il montaggio.']
    raise TypeError('Ricetta chiusura sconosciuta')
