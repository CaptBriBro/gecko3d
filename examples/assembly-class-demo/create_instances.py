# Execute in Forma Maker Studio's Python console with a fresh project.
cad.clear()
Iride = cad.define_assembly_generator(
    "Iride", "iris", outer_diameter=80, aperture=40,
    blades=4, layout="assembly"
)
a = Iride(name="Iride A", location=(0, 0, 0))
b = a.copy(name="Iride B", blades=5, location=(100, 0, 0))
b.update(blades=6)
assert len(a.parts) == 20 and len(b.parts) == 28
assert Iride.defaults['blades'] == 4
print(a.name, len(a.parts), a.parameters['blades'])
print(b.name, len(b.parts), b.parameters['blades'])
# A second independently reusable assembly, attached by translation.
GearPair = cad.define_assembly_generator("GearPair", "gear", style="pair", teeth=24, driven_teeth=18)
gears = GearPair(name="Trasmissione", location=(200, 0, 0))
b.attach(gears, offset=(100, 0, 0))
b.update(location=(110, 0, 0))
assert gears.location == (210, 0, 0)
print(gears.name, len(gears.parts), gears.location)
