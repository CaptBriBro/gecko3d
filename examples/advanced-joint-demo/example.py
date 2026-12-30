# Incollare nella console Python di Forma Maker Studio v2.3.
# Due corpi autonomi già disegnati; coordinate del punto in spazio globale.
base = cad.box(30, 30, 12, location=(0, 0, 6), name='Base')
cover = cad.box(30, 30, 12, location=(60, 0, 6), name='Coperchio')
Hinge = cad.face_coupling_preset(
    style='hinge', width=16, length=15, diameter=3,
    collar=1, clearance=.25, angle=0
)
parts = Hinge(
    base, cover,
    first_face=dict(point=(0,0,12), normal=(0,0,1), x_dir=(1,0,0)),
    second_face=dict(point=(60,0,12), normal=(0,0,1), x_dir=(1,0,0))
)
jid = cad.face_couplings(base)[0]['coupling_id']
# Regola l'angolo mantenendo i tre identificatori.
parts = cad.update_face_coupling(jid, angle=60)
print([o.name for o in parts])
# Controllo CAD dell'intero progetto alla posa corrente.
print(cad.check_interferences())
# Preset indipendente, da applicare a un'altra coppia compatibile.
HingeLarge = Hinge.copy(diameter=4, width=20)
