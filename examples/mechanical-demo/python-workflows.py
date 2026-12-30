# Run in Forma's trusted local Python console. Select one workflow at a time.
# 1. Gear and motor mounting flange, dimensions in mm.
cad.gear(style='pair', teeth=24, driven_teeth=18, module=1, bore=5, thickness=5)
# Motor dimensions are an example, not a datasheet for every stepper.
flange, = cad.motor_mount(motor_type='stepper', width=42, length=42,
    hole_spacing_x=31, hole_spacing_y=31, hole_diameter=3.4, center_opening=22)
flange.location = (60, 0, 0)
# 2. Split a large box and generate alignment dowels.
large = cad.box(280, 65, 24, (0, 90, 12), 'Corpo grande')
cad.split(large, bed_x=220, bed_y=220, bed_z=250,
    margin=2, pin_diameter=4, pin_depth=5, pins_per_seam=2)
# 3. Generate matching peg/socket joints automatically.
a = cad.parametric({'kind':'rectangle','width':30,'length':20}, height=8,
    name='Base', location=(0,160,0))
b = cad.parametric({'kind':'rectangle','width':30,'length':20}, height=8,
    name='Coperchio', location=(40,160,0))
cad.joint(a,b,kind='peg',automatic=True,count=2)
# 4. In a project containing electronic components and terminals, uncomment:
# cad.optimize_package(allow_stack=True, vertical_gap=8, max_width=50,
#                      max_length=40, max_height=50)
# cad.generate_enclosure(retention=True,lid_style='screws')
# 5. Multipart iris prototype (motion and assembly fit not validated):
# parts = cad.iris(outer_diameter=80, aperture=40, blades=6,
#                  driver_travel=18, blade_swing=50, layout='exploded')
# parts = cad.regenerate_iris(parts[0], blades=5, layout='print')
# print([(p.name, p.mechanical_role, p.id) for p in parts])
