# Forma Python console, empty project. Millimetres.
Gear = cad.define_assembly_generator('GearKey', 'gear', teeth=24, bore=6,
    bore_shape='keyed', bore_key_width=2, bore_key_depth=1)
a = Gear(name='Ruota con chiavetta')
b = a.copy(name='Scanalata', bore_shape='spline', bore_key_width=1.2,
    bore_spline_count=6, location=(40,0,0))
Adapter = cad.define_assembly_generator('Adapter', 'drive', style='shaft_adapter',
    width=16, bore=6, bore_shape='keyed', secondary_bore=5, secondary_shape='d',
    socket_depth=6, thickness=5, set_screw_diameter=2)
c = Adapter(name='Adattatore',location=(80,0,0))
Screw = cad.define_assembly_generator('Screw', 'drive', style='lead_screw',
    bore=6, width=16, stroke=9, travel=0, thread_pitch=3, thread_depth=.8, clearance=.25)
d = Screw(name='Vite e madrevite',location=(0,50,0))
d.update(travel=7)
