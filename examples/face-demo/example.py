# Paste into the trusted local Forma Python console. Units: mm.
wall = cad.box(4, 100, 80, location=(2, 0, 40), name='Parete verticale')
parts = cad.face_hatch(wall, point=(4, 0, 40), normal=(1, 0, 0), x_dir=(0, 0, 1))
f = cad.face_features(wall)[0]
cad.update_face_feature(wall, f['id'], layout='open')
wall.rotation_euler = (0, 0.7853981634, 0)
block = cad.box(30, 25, 12, location=(100, 0, 6), name='Supporto magnete')
cad.face_fastener(block, point=(115, 0, 6), normal=(1, 0, 0), diameter=5, depth=2)
Supporto = cad.define_template(block, 'SupportoMagnetico')
copy = Supporto(width=42, location=(160, 0, 0))
