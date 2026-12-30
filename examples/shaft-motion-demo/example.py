# Forma Python console, empty project.
Gear = cad.define_assembly_generator('GearD', 'gear', teeth=24, bore=6, bore_shape='d', bore_flat_depth=1.5)
a = Gear(name='Ruota D')
b = a.copy(name='Semicerchio', bore_flat_depth=3, location=(40,0,0))
b.update(bore_angle=90)
Slitta = cad.define_assembly_generator('Slitta','drive',style='rack_pinion',teeth=20,driven_teeth=24,bore_shape='d')
s = Slitta(name='Slitta',location=(0,60,0))
s.update(drive_angle=30)
