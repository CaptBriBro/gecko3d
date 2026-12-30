import bpy
import math

cad.clear()
plate = cad.box(6, 4, 0.8, (0, 0, 0.4), 'Piastra')
cad.color(plate, '#82b4d8')
for x in (-2, 2):
    for y in (-1.2, 1.2):
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.35, depth=2, location=(x,y,0.4))
        cad.subtract(plate, bpy.context.object)

cad.extrude([(0,0),(1.5,0),(1.5,1.5),(0,1)],
            1.2, 'Profilo estruso').location = (4,0,0)
bpy.context.view_layer.objects.active = plate
print('Piastra con quattro fori generata!')
