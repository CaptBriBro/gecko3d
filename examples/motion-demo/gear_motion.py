# Eseguire in una scena vuota con progetto completo.
# Gli ingranaggi sono due classi separate; si conserva la fase nominale
# della ricetta pair del generatore (non una prova di ingranamento).
base = cad.box(72, 42, 3, location=(0, 0, -6), name="Base ricetta")
Base = cad.define_assembly([base], "BaseGear")
base.hide_set(True)
fixed = Base(name="Telaio", location=(15, 0, -6))
master_a, master_b = cad.gear(style="pair", teeth=20, driven_teeth=40,
                              module=1, thickness=3, bore=5, backlash=.2)
Driver = cad.define_assembly([master_a], "Ruota20", use_generator=False)
Follower = cad.define_assembly([master_b], "Ruota40", use_generator=False)
master_a.hide_set(True)
master_b.hide_set(True)
a = Driver(name="Motore", location=(0, 0, 0))
b = Follower(name="Condotto", location=(30, 0, 0))
a.constrain_revolute(fixed, minimum=-60, maximum=60)
b.constrain_revolute(fixed, minimum=-90, maximum=90)
b.couple_gear(a, driver_teeth=20, driven_teeth=40)
# Scansione non distruttiva, quindi comando della trasmissione.
report = a.sweep(steps=5)
a.rotate_to(30)
print("Motore", a.revolute["angle"], "Condotto", b.revolute["angle"])
print(report)
