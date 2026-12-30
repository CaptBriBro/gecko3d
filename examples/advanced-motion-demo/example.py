# Forma Python console: run in an empty project.
Planetary = cad.define_assembly_generator('Planetario','drive',style='planetary',teeth=20,planet_teeth=16,module=1,backlash=.25)
a = Planetary(name='Planetario Z20 Z16 Z52')
# Independently parameterized actuator, not a physical motor model.
Actuator = cad.define_assembly_generator('Attuatore','drive',style='linear_actuator',stroke=30,travel=5,bore=5)
b = Actuator(name='Stelo 5 mm',location=(80,0,0))
c = b.copy(name='Stelo 20 mm',travel=20,location=(100,0,0))
