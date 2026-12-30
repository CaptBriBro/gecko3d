# Aprire before-project.json, poi eseguire nella console Python locale.
settings = dict(fixed=dict(instance_id='a', name='P'),
                moving=dict(instance_id='b', name='Q'),
                compatibility_confirmed=True, gap=2)
proposal = cad.mate_spatial_ports(**settings)
print(proposal['moving_after'])
# Confermare la compatibilità fisica e la posa prima di applicare.
cad.mate_spatial_ports(apply=True, **settings)
route = dict(name='Cavo 1', start=(-16,0,5), end=(30,0,5),
             diameter=1, clearance=.5)
preview = cad.route_spatial_cable(**route)
print(preview['path'], preview['report'])
cad.route_spatial_cable(apply=True, **route)
parts = cad.generate_spatial_case(clearance=3)
print(cad.package_study()['spatial']['cables'])
