# Forma Python console, no LLM required.
Hub = cad.define_assembly_generator('Mozzo','drive',style='clamp_hub',width=28,thickness=10,bore=6,bore_shape='d',bore_flat_depth=1.5,bore_clearance=.15)
a=Hub(name='Mozzo A')
b=a.copy(name='Mozzo B',location=(40,0,0),bore=5)
Bearing = cad.define_assembly_generator('Supporto','drive',style='bearing_mount')
c=Bearing(name='Cuscinetto',location=(90,0,0))
Iris = cad.define_assembly_generator('IrideConPresa','iris',blade_profile='curved',drive_post_diameter=3,drive_post_height=7,layout='assembly')
d=Iris(name='Iride',location=(170,0,0));d.update(actuation=.5)
print(len(d.parts),d.parameters['actuation'])
