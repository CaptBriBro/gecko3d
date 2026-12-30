# Eseguire nella console Python locale dopo aver aperto planar-project.json.
# Identificatori reali del progetto dimostrativo; per altri progetti usare i propri ID.
cad.package_pose('module:sensor', pivot=(25,-12,2.8),
                 rotation=(90,0,0), translation=(0,0,20))
for x in (16,34):
    cad.box(4,5,4.2,location=(x,-14.5,3.7),name='Appoggio manuale')
report = cad.package_study()
print('Ingombro totale:', report['spatial']['bounds'])
print('Porte:', report['spatial']['ports'])
print('Possibili sovrapposizioni:',report['collisions'])
print('Reti inter-unità da definire:',report['spatial']['unrouted_nets'])
# Per tornare al layout planare rimuovere tutte le pose attive:
# cad.package_pose('module:sensor',reset=True)
# Gli appoggi CAD manuali non vengono rimossi automaticamente.
