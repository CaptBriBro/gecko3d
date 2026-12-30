# Universal Quick Lock — v2.19.0-dev.17.4

## Cartuccia con fermo a baionetta
Il telaio e l’inserto passante/cieco conservano le interfacce della dev.17.3. Il perno opzionale presenta un traversino che attraversa un’asola e ruota in una camera interna. Nella posa nominale il traversino è orientato lungo Y locale; ruotare di 90° per allinearlo all’asola X, quindi estrarre lungo +Z. Per inserire, invertire la sequenza. Non forzare l’estrazione da bloccato. Non è un sistema imperdibile, non ha detent né garanzia di resistenza alla rotazione accidentale.

| Campo | Valore predefinito | Note |
|---|---|---|
| `pin_lock` | `free` | `free` (legacy), `bayonet` |
| `pin_lug` | 1 mm | Sporgenza radiale del traversino, 0,6–2 mm |
| `pin_diameter` | 3 mm | Diametro stelo |
| `pin_embed` | 2,5 mm | Profondità sede, vincolata al fondo residuo |
| `clearance` | 0,25 mm | Gioco nominale per lato |
| `frame_thickness` | 4 mm | Minimo fondo 1 mm sotto sede |

Il traversino ha altezza 0,8 mm e larghezza 0,55 volte il diametro stelo. La geometria rifiuta configurazioni con labbro residuo <0,8 mm, sporgenza insufficiente o camera troppo larga. Il backend campiona 13 angoli e 9 posizioni di estrazione; verifica anche l’interferenza positiva a perno bloccato e il blocco dello scorrimento. Non è un solver continuo né un test di carico. La camera è un sottosquadro: provare stampabilità, ponti, giochi e pulizia dei supporti con provini prima di ogni uso. Non è prevista una sede anti-rotazione o un indicatore sulla testa.

```python
Porta = cad.define_assembly_generator("PortaRapida", "door_cartridge", pin_lock="bayonet", pin_lug=1, variant="blind")
a = Porta(name="Porta A")
a.update(pin_lug=1.2)
```

Montaggio su corpo autonomo (esempio su piastra 80×80×4 mm):

```python
p = cad.box(80, 80, 4, location=(0, 0, 2))
cad.face_cartridge(p, point=(0,0,4), normal=(0,0,1), recess_depth=1, pin_lock="bayonet")
```

Per progetti legacy i nuovi campi sono opzionali e il comportamento predefinito resta `free`. Il montaggio associativo rimane limitato a facce piane di corpi autonomi. UI sperimentale; integrazione nelle ricette dei box/formicai e case ECAD, fermo strutturale senza viti e perno imperdibile restano aperti. Prossimo incremento dev.18, senza altre sottoversioni obbligatorie.
