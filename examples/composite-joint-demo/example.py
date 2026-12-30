# Incollare nella console Python di Forma Maker Studio v2.4.
# Scatola cava, coperchio, cerniera posteriore e chiusura a scatto anteriore.
base = cad.parametric(profile=dict(kind='rectangle',width=60,length=44), height=24,
                      features=[dict(kind='box_cut',width=40,length=24,z=4,height=21)],name='Scatola')
cover = cad.box(60,44,8,location=(80,0,4),name='Coperchio')
parts = cad.face_couple(base,cover,
    first_face=dict(point=(0,17,24),normal=(0,0,1),x_dir=(1,0,0)),
    second_face=dict(point=(80,-17,8),normal=(0,0,1),x_dir=(1,0,0)),
    style='hinge',width=20,length=5,diameter=3,collar=1,clearance=.25)
hinge_id = cad.face_couplings(base)[0]['coupling_id']
parts = cad.face_couple(base,cover,
    first_face=dict(point=(0,-17,24),normal=(0,0,1),x_dir=(1,0,0)),
    second_face=dict(point=(0,-17,24),normal=(0,0,-1),x_dir=(1,0,0)),
    style='snap',width=6,length=2,depth=5,collar=1,clearance=.25)
snap_id = cad.face_couplings(base)[1]['coupling_id']
# Aggiungi due sedi magnete contrapposte, distanti dal gancio.
for x in (-19,19):
    parts = cad.face_couple(base,cover,
        first_face=dict(point=(x,-17,24),normal=(0,0,1),x_dir=(1,0,0)),
        second_face=dict(point=(x,-17,24),normal=(0,0,-1),x_dir=(1,0,0)),
        style='magnet',diameter=5,depth=2,clearance=.25)
# Salva il gruppo completo, incluso il perno derivato, come classe.
Scatola = cad.define_assembly(parts,'ScatolaComposta',use_generator=False)
prima = Scatola(name='Variante A',location=(100,0,0))
seconda = prima.copy(name='Variante B',location=(190,0,0),joint_c1_diameter=3.2,joint_c2_clearance=.35)
seconda.update(m1_width=70,m2_width=70)
print(seconda.parameters)
