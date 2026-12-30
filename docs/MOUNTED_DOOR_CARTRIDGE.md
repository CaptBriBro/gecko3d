# Cartuccia associativa su faccia — v2.19.0-dev.17.3

La libreria `door_cartridge` è riutilizzata senza duplicare profili, quote o geometria. Il comando `face_cartridge` monta la cartuccia su una faccia piana esterna di un solido autonomo, ricavando nel supporto il passaggio rettangolare, uno scasso opzionale e quattro fori pilota se `mount_diameter > 0`. Telaio, inserto e perno rimangono tre solidi indipendenti ed esportabili. Il riferimento locale è ricostruito dal prefisso della timeline del supporto. Punto e normale del comando sono globali; U (`x_dir`) definisce la direzione X della cartuccia, V = normale × U. Il punto è il centro del passaggio (non il centro geometrico del telaio asimmetrico).

## Parametri specifici del montaggio (mm)

| Campo | Default | Significato / vincolo |
|---|---:|---|
| `wall_depth` | 4 | Spessore locale della parete; verifica del passaggio subito oltre questa quota |
| `recess_depth` | 0 | Scasso rettangolare opzionale; massimo spessore telaio, almeno 0,8 mm di parete residua |
| `recess_clearance` | 0,25 | Gioco per lato nello scasso, applicato solo se presente |
| `pilot_diameter` | 2,2 | Diametro pilota inferiore al foro passante del telaio |
| `pilot_depth` | 2 | Profondità dal fondo scasso; residuo almeno 0,8 mm |

Tutti i campi della ricetta autonoma (vedi `UNIVERSAL_DOOR_CARTRIDGE.md`) sono disponibili salvo `layout` e `kind`, sostituito da `face_cartridge`. Il montaggio genera la posa nominale. `mount_diameter=0` disabilita piloti e fori telaio (non offre alcuna ritenzione). I piloti non rappresentano filetti; viti da scegliere e verificare. La sede è rettangolare, non un contorno fresato individuale; l'intera impronta deve avere materiale continuo prima delle lavorazioni. Non è consentito tagliare oltre la parete dichiarata o invadere bordi, aperture già presenti e raccordi. I controlli sono conservativi. La luce viene sondata subito dietro la parete, non in tutto il volume della scatola. Corsa di inserto e perno campionata in nove pose contro la geometria del supporto.

## Python / API / wizard

```python
parts = cad.box_closure(style='recess_adjustable', width=100, length=90,
    height=55, wall=4, corner_radius=5, layout='assembly')
# Il risultato ha due parti: corpo e coperchio (in quest'ordine per questa ricetta).
body = parts[0]
cad.face_cartridge(body, point=(50, 0, 26), normal=(1, 0, 0),
    x_dir=(0, 1, 0), wall_depth=4, recess_depth=1,
    recess_clearance=0.25, opening_width=12, opening_length=10,
    variant='open', mount_diameter=3.2, pilot_diameter=2.2, pilot_depth=2)
feature = cad.face_features(body)[-1]
cad.update_face_feature(body, feature['id'], variant='blind', opening_width=14)
# cad.remove_face_feature(body, feature['id'])
```

La variante cieca e quella aperta mantengono gli identificativi delle tre parti. Il supporto rimane una timeline parametrica: le parti collegate seguono posizione e rotazione del corpo. L'aggiornamento passa dal servizio condiviso `MechanicalCommand`; la rimozione elimina il gruppo e ripristina il prefisso geometrico quando non ci sono altre dipendenze incompatibili. Il wizard `FaceAttachmentWizard.svelte` include i campi (GUI sperimentale, non compilata nel browser). Riferimenti a facce planari su corpi autonomi con scala unitaria; non superfici curve, non elementi generati/gestiti da ECAD o istanze OOP, non lavorazioni su solidi STEP importati. Per una scatola generata ma non legata a una classe è supportata l'applicazione esplicita sul corpo, in layout assembly. Non è ancora una lista di porte nella ricetta `box_closure`/`modular_nest`: prima di sostituire l'intero gruppo, rimuovere i collegamenti. L'ancoraggio conservativo può richiedere riselezione se la topologia cambia. Per i componenti collegati usare il comando dedicato, non trasformazioni individuali.

## Limiti di montaggio e sicurezza

Il perno non è imperdibile, non è autobloccante e può sfilarsi se la gravità non lo trattiene. Una parete verticale è un esempio geometrico, non un montaggio validato per uso reale; il fermo rapido per chiavi strutturali è ancora da sviluppare. Viti non modellate, nessuna prova di tenuta, resistenza, ventilazione, forza o anti-fuga. Il prototipo non deve essere usato con animali vivi prima di verifiche fisiche. Il cambio di inserto espone il foro durante il montaggio. Il controllo collisioni del comando riguarda supporto, parti collegate allo stesso host, e componenti dello stesso gruppo meccanico; non certifica l'intera rete, né l'intera traiettoria con altri moduli.

Esempio: `examples/mounted-cartridge-demo/generate.py` genera una scatola con cartuccia passante sulla parete e una piastra con cartuccia cieca sulla faccia superiore. `render.py` crea le viste a partire dagli STL. Vedi risultati e registro verifiche.

> Aggiornamento dev.17.4: vedere [Quick Lock — completamento](QUICK_LOCK_COMPLETION.md) per ponte imperdibile, baionetta protetta, fermi strutturali senza attrezzi e ricette box. Le limitazioni sopra riportate sono storiche.
