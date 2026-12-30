# Incollare nella console Python di Forma Maker Studio.
points=[(0,0),(9,.3),(10,4),(-.2,5)]
constraints=[dict(kind='fix',a=0,point=(0,0)),dict(kind='horizontal',a=0),dict(kind='vertical',a=1),dict(kind='horizontal',a=2),dict(kind='vertical',a=3),dict(kind='length',a=0,value=10),dict(kind='length',a=1,value=5)]
body=cad.parametric(dict(kind='polygon',points=points,constraints=constraints),height=2)
cad.advanced_cad(body,dict(kind='oriented_extrude_cut',section=dict(profile=dict(kind='circle',radius=.5)),height=2),face=dict(point=(5,2.5,2),normal=(0,0,1),x_dir=(1,0,0)))
print(cad.measure(body))
cad.update_sketch(body,[dict(c,value=20) if c['kind']=='length' and c['a']==0 else c for c in constraints])
print(cad.measure(body))
print(cad.measure_faces(body))
