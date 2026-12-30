# Forma Maker Studio local Python console. Millimetres and degrees.
profile = dict(kind='mixed', entities=[
    dict(kind='segment', id='bottom', start=(-5,0), end=(5,0)),
    dict(kind='arc', id='right', center=(5,5), radius=5, start_angle=-90, sweep=180),
    dict(kind='segment', id='top', start=(5,10), end=(-5,10)),
    dict(kind='arc', id='left', center=(-5,5), radius=5, start_angle=90, sweep=180)
], constraints=[
    dict(kind='tangent', a=a, b=b) for a,b in
    [('bottom','right'),('right','top'),('top','left'),('left','bottom')]
] + [
    dict(kind='fix', a=dict(entity='bottom',point='start'), point=(-5,0)),
    dict(kind='horizontal', a='bottom'),
    dict(kind='length', a='bottom', value=10),
    dict(kind='radius', a='right', value=5),
    dict(kind='radius', a='left', value=5),
    dict(kind='coincident', a=dict(entity='right',point='end'), b=dict(entity='top',point='start'))
])
def build(cad):
    print(cad.solve_mixed_sketch(profile))
    return cad.parametric(profile, height=2, name='Stadium')

def resize(cad, body):
    updated={**profile, 'constraints':[dict(c,value=4) if c['kind']=='radius' else c for c in profile['constraints']]}
    return cad.update_mixed_sketch(body,updated)

# The local Forma console provides cad. Importing the module does not mutate a scene.
if 'cad' in globals():
    body=build(cad)
    print(cad.measure(body))
    body=resize(cad,body)
    print(cad.measure(body))
