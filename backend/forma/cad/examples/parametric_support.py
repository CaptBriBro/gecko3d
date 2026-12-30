# Forma Maker Studio CAD console: dimensions in mm. Not native Blender.
cad.clear()
plate = cad.parametric(
    profile={'kind': 'rectangle', 'width': 40, 'length': 24},
    height=3,
    features=[
        {'kind': 'fillet', 'radius': 2, 'edges': 'vertical'},
        {'kind': 'hole', 'x': -14, 'y': 0, 'diameter': 3.2},
        {'kind': 'hole', 'x': 14, 'y': 0, 'diameter': 3.2},
        {'kind': 'boss', 'x': 0, 'y': 0, 'diameter': 8, 'height': 5},
        {'kind': 'hole', 'x': 0, 'y': 0, 'diameter': 2.8, 'through': False, 'depth': 4},
    ], name='Supporto elettronica')
print('Supporto con timeline parametrica creato.')
