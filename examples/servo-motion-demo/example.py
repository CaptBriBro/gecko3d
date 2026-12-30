# Run inside the trusted local Forma Python console.
IrideServo = cad.define_assembly_generator(
    'IrideServo', 'iris', blade_profile='curved', layout='assembly',
    drive_post_diameter=3, drive_post_height=12, servo_linkage=True,
    servo_shaft_shape='d', servo_flat_depth=1,
)
a = IrideServo(name='Iride motorizzata')
a.update(actuation=.5)
# Other classes can be instantiated in a separate project:
# bearing = cad.drive(style='bearing_mount', bearing_retainer=3)
# belt = cad.drive(style='toothed_belt', teeth=20, belt_teeth=52)
# worm = cad.drive(style='worm_pair', bore=6, driven_teeth=24)
# report = cad.iris_motion(steps=5, blade_profile='curved',
#                        drive_post_diameter=3, drive_post_height=12,
#                        servo_linkage=True, servo_shaft_shape='d')
