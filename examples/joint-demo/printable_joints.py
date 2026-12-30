# Run in Forma's Python console in an empty project.
# Pairs remain separated for printing; assembly is along local Z.
styles = [
    ('peg', dict(diameter=5, depth=4)),
    ('screw', dict(diameter=4, depth=4)),
    ('tongue', dict(width=13, length=7, depth=4, angle=0)),
    ('trapezoid', dict(width=13, length=8, taper=.55, depth=4, angle=20)),
]
for i, (kind, params) in enumerate(styles):
    a = cad.box(32, 24, 8, location=(0, i*38, 4), name=kind+' / lower')
    b = cad.box(32, 24, 8, location=(45, i*38, 4), name=kind+' / upper')
    preset = cad.joint_preset(kind=kind, clearance=.25, **params)
    preset(a, b)
    print(kind, cad.joint_recipes(a))

# Example: paired regeneration (no duplicate features).
# joint_id = next(iter(cad.joint_recipes(a)))
# cad.update_joint(a, b, joint_id, clearance=.35)
