# Local trusted Forma console with a full Project; mm and degrees.
def build(cad):
    body=cad.parametric(dict(kind='rectangle',width=30,length=20),height=4,
        features=[dict(kind='hole',id='seed',x=-8,diameter=2)],name='Pattern plate')
    body=cad.pattern_feature(body,'seed',mode='linear',vector=(8,0,0),count=3)
    cad.define_template(body,'PatternPlate',bindings={'diameter':['timeline.features.seed.diameter']})
    return cad.instance(body.id)


def resize(body):
    return body.update(diameter=3)


if 'cad' in globals():
    body=build(cad)
    print(cad.measure(body))
    body=resize(body)
    print(cad.measure(body))
