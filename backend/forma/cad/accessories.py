"""Timeline-based accessory solids, compatible with the general CAD engine."""
from .access import AccessKernel as A
from .mechanisms import MechanismKernel as M
from ..domain.accessories import VentGrilleSettings, TubeHolderSettings, SensorBezelSettings

EPS=.02
WEB=.8

def holes(fs,w,l,rim,d,h):
    if not d:return
    if rim<d+2*WEB:raise ValueError('Bordo insufficiente per i fori di montaggio')
    for x in (-1,1):
        for y in (-1,1):A.cyl(fs,'cut',x*(w-rim)/2,y*(l-rim)/2,-EPS,d,h+2*EPS,'Foro montaggio')

def generate(s):
    fs=[]
    if isinstance(s,VentGrilleSettings):
        w,l,t,r=s.width,s.length,s.thickness,s.rim
        iw,il=w-2*r,l-2*r
        if min(iw,il)<2*WEB or s.mesh_overlap+WEB>r or t-s.mesh_depth<WEB:raise ValueError('Griglia: bordo o spessore insufficiente')
        if s.mount_diameter and r/2-s.mount_diameter/2-s.mesh_overlap<WEB:raise ValueError('Griglia: sede rete troppo vicina ai fissaggi')
        gap=(iw-s.slot_count*s.slot_width)/(s.slot_count+1)
        if gap<WEB:raise ValueError('Griglia: nervature insufficienti')
        for i in range(s.slot_count):
            x=-iw/2+gap+s.slot_width/2+i*(s.slot_width+gap)
            A.box(fs,'cut',x,0,-EPS,s.slot_width,il,t+2*EPS,'Feritoia')
        if s.mesh_depth:A.box(fs,'cut',0,0,t-s.mesh_depth,iw+2*s.mesh_overlap,il+2*s.mesh_overlap,s.mesh_depth+EPS,'Sede rete')
        holes(fs,w,l,r,s.mount_diameter,t)
        name,role,profile='Griglia con sede rete','vent_grille',M.rect(w,l)
        notes=[f'Sezione nominale feritoie: {s.slot_count*s.slot_width*il:.2f} mm². Rete e ferramenta non incluse; portata e anti-fuga non validati.']
    elif isinstance(s,TubeHolderSettings):
        r=s.tube_diameter/2+s.clearance;outer=r+s.wall;t=s.base_thickness
        w=2*(outer+s.flange_margin);l=w
        if s.height<t+2 or (s.outlet_diameter and s.outlet_diameter/2>r-WEB):raise ValueError('Portaprovetta: battuta o altezza insufficiente')
        A.cyl(fs,'add',0,0,t-EPS,2*outer,s.height-t+EPS,'Collare portaprovetta')
        A.cyl(fs,'cut',0,0,t,2*r,s.height-t+EPS,'Sede provetta')
        if s.outlet_diameter:A.cyl(fs,'cut',0,0,-EPS,s.outlet_diameter,t+2*EPS,'Uscita inferiore')
        holes(fs,w,l,s.flange_margin,s.mount_diameter,t)
        name,role,profile='Portaprovetta verticale','test_tube_holder',M.rect(w,l)
        notes=['Provetta nominale appoggiata sulla battuta, non serrata. Non è un dosatore né un serbatoio stagno; stoppino, provetta, tenuta e ritenzione fisica da verificare.']
    elif isinstance(s,SensorBezelSettings):
        sw=s.device_width+2*s.clearance;sl=s.device_length+2*s.clearance;t=s.thickness
        w,l=sw+2*s.rim,sl+2*s.rim
        if t-s.seat_depth<WEB or (s.device_width-s.window_width)/2<WEB or (s.device_length-s.window_length)/2<WEB:raise ValueError('Display: appoggio o spessore insufficiente')
        A.box(fs,'cut',0,0,-EPS,s.window_width,s.window_length,t+2*EPS,'Finestra display')
        A.box(fs,'cut',0,0,-EPS,sw,sl,s.seat_depth+EPS,'Sede posteriore sensore')
        holes(fs,w,l,s.rim,s.mount_diameter,t)
        name,role,profile='Cornice sensore/display','sensor_bezel',M.rect(w,l)
        notes=['Sede posteriore nominale, dispositivo e ritenzione posteriore non inclusi. Verificare quote reali, cablaggio, accessibilità e fissaggio.']
    else:raise TypeError('Accessori: ricetta sconosciuta')
    row=M.body(name,profile,t,fs);row.update(mechanical_role=role,color='#548db8',assembly_pose={'position':[0,0,0],'rotation':[0,0,0]})
    sh=A.shape(row)
    if not sh.isValid() or len(sh.Solids())!=1:raise ValueError('Accessorio: solido non valido')
    if isinstance(s,VentGrilleSettings) and s.retainer_thickness:
        from .fastener_kits import generate as kit
        from ..domain.fastener_kits import RetainingFrameSettings
        if not s.mesh_depth or not s.mount_diameter:raise ValueError('Ritenzione rete: servono sede rete e fori di fissaggio')
        frame=kit(RetainingFrameSettings(width=w,length=l,thickness=s.retainer_thickness,opening_width=iw,opening_length=il,mount_diameter=s.mount_diameter,mount_inset=r/2))[0][0]
        frame['assembly_pose']['position']=[0,0,t];frame.update(frame['assembly_pose'])
        A.free(sh,A.shape(frame),'griglia e cornice')
        return [row,frame],notes+['Cornice sovrapposta con fori allineati; rete e viti reali escluse.']
    return [row],notes
