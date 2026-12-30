# Open before-project.json, then run in the trusted local Python console.
route = dict(name='Cavo 1', start=(-16,0,5), end=(30,0,5),
             diameter=1, clearance=.5, min_bend_radius=2)
preview = cad.route_spatial_cable(**route)
print(preview['report'])
cad.route_spatial_cable(apply=True, **route)
options = dict(clearance=3, cable_saddles=True, saddle_width=3, saddle_wall=1.5)
print(cad.preview_spatial_case(**options)['mounting'])
parts = cad.generate_spatial_case(**options)
print(cad.package_study()['spatial']['cables'])
