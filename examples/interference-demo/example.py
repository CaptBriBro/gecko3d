# Run in Forma's trusted local Python console on an empty project.
master = cad.box(10, 10, 10, location=(-100,0,0), name='Master')
Block = cad.define_assembly([master], 'Block', formulas={'m1_height':'m1_width'})
fixed = Block(name='Fixed', location=(0,0,0))
moving = Block(name='Moving', location=(20,0,0))
moving.constrain_slider(fixed, axis=(-1,0,0), minimum=0, maximum=20)
print(moving.sweep(steps=5))
moving.slide_to(15)
print(cad.check_interferences(moving.parts))
