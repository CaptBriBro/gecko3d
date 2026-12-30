# Eseguire nella console Python locale dopo aver aperto before-project.json.
options = dict(max_width=35, max_length=28, max_height=50, gap=2)
proposal = cad.optimize_spatial_package(**options)
print('Prima:', proposal['before'])
print('Proposta:', proposal['after'])
# Conferma esplicita: ricalcola e applica le pose.
cad.optimize_spatial_package(apply=True, **options)
parts = cad.generate_spatial_case(clearance=2, wall=2, floor=2, lid=2)
report = cad.package_study()
print('Reti da instradare:', report['spatial']['unrouted_nets'])
print('Sovrapposizioni:', report['collisions'])
