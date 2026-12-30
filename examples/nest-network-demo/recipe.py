"""Run in the trusted local Forma Python console. A chain of three connected modules."""
Nest = cad.define_assembly_generator('ModuloRete','modular_nest', width=100,length=64,chambers=1,layout='assembly',top_enabled=True,bottom_enabled=True,screw_count=0,lock_screw=False)
a = Nest(name='A')
b = Nest(name='B',location=(300,0,0))
c = Nest(name='C',location=(600,0,0))
b.mate_nest(a,axis='x')
c.mate_nest(b,axis='x')
print(b.location,c.location)  # 100.25, 200.50 along X
# After changing A alone, B and C both shift 5 mm.
a.update(width=110)
print(b.location,c.location)  # 105.25, 205.50 along X
