# Eseguire nella console Python locale dopo aver aperto before-project.json.
options = dict(clearance=4, wall=2, floor=2, lid=2,
    floor_supports=True, support_width=2,
    vertical_guides=True, guide_clearance=0.3, guide_height=4,
    port_openings=True, port_clearance=0.4, check_extraction=True,
    cable_paths=[dict(name='Libero', points=[(-19,4,10),(-13,4,10)],
                      diameter=1, clearance=0.2)])
report = cad.preview_spatial_case(**options)
print(report['mounting'])
# Confermare solo dopo aver verificato il report.
parts = cad.generate_spatial_case(**options)
print(cad.package_study()['collisions'])
