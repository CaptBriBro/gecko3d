"""Sketch with two exact circular holes, in mm."""
def profile(r=2):
    p=dict(kind='mixed',entities=[dict(kind='circle',id='outer',center=(0,0),radius=10)],
           holes=[[dict(kind='circle',id=id,center=(x,0),radius=2)] for id,x in [('left',-4),('right',4)]],constraints=[])
    for id,x,radius in [('outer',0,10),('left',-4,r),('right',4,2)]:
        p['constraints'] += [dict(kind='fix',a=dict(entity=id,point='center'),point=(x,0)),dict(kind='radius',a=id,value=radius)]
    return p

def build(cad):
    return cad.parametric(profile(),height=2)

def resize(cad,body):
    return cad.update_mixed_sketch(body,profile(3))

if 'cad' in globals():
    body=build(cad)
    print(cad.measure(body))
    body=resize(cad,body)
    print(cad.measure(body))
