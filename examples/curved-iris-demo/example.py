# Forma Python console. No LLM required.
Iride = cad.define_assembly_generator('IrideCurva','iris',blade_profile='curved',outer_diameter=80,aperture=40,blades=6,layout='assembly')
a = Iride(name='Aperta')
b = a.copy(name='Chiusa',location=(110,0,0),actuation=1)
for sample in cad.iris_curve(steps=5,blade_profile='curved'):
    print(sample['actuation'],sample['area_mm2'])
print(cad.check_interferences(b.parts))
