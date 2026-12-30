# Incollare nella console Python locale di Forma Maker Studio.
body = cad.parametric(dict(kind='rectangle', width=30, length=20), height=4)
section = dict(plane=dict(origin=(-8,0,0), normal=(0,0,1), x_dir=(1,0,0)),
               profile=dict(kind='circle', radius=1))
cad.advanced_cad(body, dict(kind='pattern_cut', section=section, height=4,
                            mode='linear', vector=(8,0,0), count=3))
print(cad.measure(body))
