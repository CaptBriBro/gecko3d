# Incolla nella console Python di Forma Maker Studio.
base = cad.box(30,30,12,location=(0,0,6),name='Supporto A')
cover = cad.box(30,30,12,location=(60,0,6),name='Supporto B')
Joint = cad.face_coupling_preset(style='trapezoid',width=6,length=5,depth=2,clearance=.25)
Joint(base,cover,dict(point=(15,0,6),normal=(1,0,0),x_dir=(0,0,1)),dict(point=(60,0,12),normal=(0,0,1),x_dir=(1,0,0)))
jid = cad.face_couplings(base)[0]['coupling_id']
cad.update_face_coupling(jid,separation=14)
# cad.update_face_coupling(jid,separation=0)
