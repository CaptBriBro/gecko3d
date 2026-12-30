# Forma Maker Studio console. Run in a new project with no SupportoPCB definition.
base = cad.parametric(
    profile={'kind': 'rectangle', 'width': 40, 'length': 24},
    height=3,
    features=[
        {'kind': 'hole', 'id': 'left', 'x': -12, 'diameter': 3.2},
        {'kind': 'hole', 'id': 'right', 'x': 12, 'diameter': 3.2},
    ],
    name='Originale', location=(0, 0, 0)
)
SupportoPCB = cad.define_template(base, 'SupportoPCB', bindings={
    'width': ['timeline.profile.width'],
    'length': ['timeline.profile.length'],
    'height': ['timeline.height'],
    'hole_diameter': [
        'timeline.features.left.diameter',
        'timeline.features.right.diameter'
    ],
})
a = SupportoPCB(name='A', width=50, hole_diameter=4, location=(65, 0, 0))
b = a.copy(name='B', height=5, location=(135, 0, 0))
a.update(width=55)
print('Default:', SupportoPCB.defaults)
print('A:', a.parameters)
print('B:', b.parameters)
assert isinstance(a, SupportoPCB)
assert a.parameters['width'] == 55 and b.parameters['width'] == 50
