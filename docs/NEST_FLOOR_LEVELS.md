# Pavimenti a livelli differenti — v2.19.0-dev.14

`NestSettings.floor_levels` è una lista opzionale di massimo 12 zone rettangolari solidali al corpo; il limite complessivo rimane 80 lavorazioni. Origine XY al centro del box, mm. Ogni zona ha centro, larghezza, profondità e rialzo sopra il fondo nominale. La rampa è facoltativa, integrata a tutta larghezza sul lato scelto (`none`, `left`, `right`, `bottom`, `top`); `ramp_length` è la proiezione orizzontale, non la lunghezza inclinata. Pendenza = atan(rise/ramp_length), massimo geometrico 45°. Il minimo geometrico di luce sopra la zona è 2 mm, non un requisito biologico.

```python
cad.modular_nest(
    width=120, length=90, height=26, chambers=1,
    left_enabled=False, right_enabled=False, screw_count=0,
    screw_style='boss',
    floor_levels=[
        dict(center=(0, 0), width=20, length=12, rise=4,
             ramp_side='left', ramp_length=12)
    ]
)
```

Il wizard Formicaio modulare contiene la sezione “Pavimenti a livelli differenti e rampe”, con aggiunta, eliminazione e modifica delle quote. Il backend è l'unico validatore geometrico. La lista è parte della ricetta della classe OOP, non un parametro scalare aggiornabile mediante `update()`. Definire classi/ricette differenti per livelli differenti; i parametri scalari preesistenti restano modificabili. Le ricette senza `floor_levels` seguono il percorso precedente.

## Vincoli
Il kernel controlla l'ingombro nella cavità arrotondata, l'intersezione B-rep con il materiale esistente e la luce minima, le zone riservate a passaggi e fissaggi, l'assenza di sovrapposizioni delle zone e il rispetto della chiusura. Le rampe sono prismi a sezione triangolare esatta, non mesh. I livelli sono aggiunti, non scavati nel fondo strutturale; non sono supportate zone organiche o rampe curve, né un riconoscimento automatico delle camere. L'impronta di ogni zona/rampa non può occupare ingressi o guide: non sono ancora supportati passaggi rialzati fra camere. Nessuna prova fisica, anti-fuga o biologica. Non certifica la GUI, il DB o l'intero progetto.

## Esempio verificato
`examples/nest-levels-demo/generate.py` genera il formicaio 174 × 87 × 26 mm, due rialzi 6/3 mm, rampe 15/10 mm, tre attacchi, otto fissaggi e pannello da 2 mm. Cornice da 3,5 mm e scasso da 3,5 mm: lo scasso da 2,5 mm scelto nell'anteprima precedente è incompatibile con il coperchio da 3,5 mm. Gli altri parametri della chiusura sono conservati. File JSON, STL, STEP, risultati numerici e render riproducibili inclusi.
