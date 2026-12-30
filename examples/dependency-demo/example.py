# Open before-project.json, then run in the trusted local Python console.
plan = dict(
    cables=[dict(name='link',
        start=dict(port=dict(instance_id='a',name='P'),offset=5),
        end=dict(port=dict(instance_id='b',name='Q'),offset=5),
        diameter=1,clearance=.5)],
    case=dict(clearance=3,cable_saddles=True)
)
preview = cad.regenerate_spatial_dependencies(plan=plan)
print(preview['stages'])
cad.regenerate_spatial_dependencies(apply=True,plan=plan)
updated = cad.regenerate_spatial_dependencies(
    apply=True,poses={'module:b':dict(translation=(0,18,0))})
print(updated['case']['outer_dimensions'])
print(cad.package_study()['spatial']['dependencies'])
