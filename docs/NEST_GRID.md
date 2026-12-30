# Formicaio modulare XY — v2.19.0-dev.9

## Uso
Nel wizard Meccanica → Formicaio modulare → Schema camere scegliere **Griglia XY e pareti personalizzabili**. Le modalità precedenti `straight` e `maze` sono conservate. La modalità `grid` usa `grid_columns` e `grid_rows` (1–8 per asse, nei limiti del budget di 80 lavorazioni). Le divisioni `grid_x_splits` e `grid_y_splits` sono frazioni strettamente crescenti tra 0 e 1 dello spazio interno, oppure null per divisioni uniformi. Si può impostare ogni tratto di parete come pieno, con passaggio oppure rimosso; le celle adiacenti si uniscono quando la separazione viene rimossa. Le pareti sono ortogonali, non curve né diagonali. Le quote delle camere sono nominali: paratie, guide e bordo del coperchio occupano spazio.

## Pareti e passaggi
`grid_edges` è una lista di override; ogni voce è `[asse, colonna, fila, offset, larghezza, altezza]`, con indici a partire da zero. L'asse `x` indica una parete parallela a Y, al confine tra colonne i e i+1 nella fila j. L'asse `y` indica una parete parallela a X, tra file j e j+1 nella colonna i. X e Y crescono da sinistra a destra e dal basso in alto. Offset in mm dal centro del tratto (direzione positiva Y per x, X per y). Larghezza -1 = rimuovere parete; 0 = parete piena; positiva >=3 mm = passaggio con altezza >=2 mm. Le aperture iniziano al livello del fondo interno. Le pareti non elencate seguono il percorso predefinito a serpentina; impostare esplicitamente le pareti desiderate per cambiare percorso. Una parete rimossa può lasciare giunzioni con pareti perpendicolari. Non è garantita la connessione fra tutte le celle con override arbitrari. Limite di 80 feature timeline del corpo: non tutte le combinazioni 8×8 sono realizzabili.

## Attacchi esterni
`left_enabled`, `right_enabled`, `top_enabled`, `bottom_enabled` controllano la presenza su ogni lato in pianta. Default legacy: sinistra e destra attivi, sopra e sotto disattivati. Maschio +X/+Y, femmina -X/-Y. I quattro attacchi condividono `opening_width`, `opening_height`, `overlap_depth`, `collar`, `clearance` e le quote della ferramenta. Le posizioni tangenziali e le quote Z iniziali sono indipendenti (`left_offset`, `right_offset` in Y; `top_offset`, `bottom_offset` in X; `*_bottom` in Z); ogni porticina ha stato `*_open` indipendente. Ogni lato abilitato aggiunge un pezzo esportabile. Disabilitare una porta elimina il relativo pezzo, non equivale a chiuderlo. Le posizioni devono evitare intersezioni con guide e viti. Le aperture top/bottom sono sulle facce laterali Y, non attraverso tetto e fondo Z.

## Esempio verificato
```python
settings = dict(width=174, length=87, height=26, wall=4.5,
    chamber_mode='grid', grid_columns=3, grid_rows=2,
    left_enabled=True, right_enabled=True, top_enabled=True, bottom_enabled=True,
    left_offset=18, right_offset=-18, screw_count=4,
    opening_width=11, passage_width=9.5, passage_height=6.5)
cad.modular_nest(**settings)

# Seconda disposizione (frazioni delle dimensioni nette; personalizzazione di tre pareti)
second = dict(settings, width=180, bottom_offset=2, bottom_open=True,
    top_enabled=False, grid_x_splits=[.30,.70], grid_y_splits=[.55],
    grid_edges=[['x',0,0,3,7,5], ['y',1,0,0,-1,0], ['y',2,0,0,0,0]])
# Accoppiamento di A con B, asse Y, senza ruotare i moduli
print(cad.nest_mating_offset(settings,second,axis='y'))
# (-2, 87.25, 0), con tolleranza 0.25 mm
A = cad.define_assembly_generator('GrigliaA','modular_nest',**settings)
a = A()
a.update(width=180)
```
Le liste grid_* fanno parte della ricetta della definizione, non dei valori scalari modificabili con update(); per cambiare una lista, generare una nuova ricetta/definizione. Le quote scalari, il numero di file/colonne (con liste compatibili) e gli stati delle porticine sono modificabili tramite update(); i ruoli esistenti conservano gli identificativi in rigenerazione. Le geometrie di prova e gli script sono in `examples/nest-grid-demo`.

## Limitazioni
Il wizard Svelte comprende pianta schematica, campi per divisioni, editor delle pareti e attivazione degli attacchi, ma la build/browser non sono verificati. L'accoppiamento è pairwise, esplicito, non persistente, verificato in cinque pose; non è una rete risolta automaticamente. Mancano profili organici, diagonali, trascinamento libero, quote indipendenti per ogni attacco e per ogni spessore di paratia, portali su Z, idratazione, ventilazione, prova fisica e anti-fuga. Il prototipo non è validato per ospitare animali. SQLModel è sostituito da Pydantic nei test isolati, non nel codice prodotto.
