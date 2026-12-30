# Routing & approvazione integrati — dev.3.1

L’archivio completo dev.3 allegato dall’utente contiene già il router, il controllo dei tagli conservativo e il pannello grafico. La dev.3.1 integra la strategia del modulo indipendente nel router esistente, senza sostituire Project, PrototypeRecipe, footprint, geometria o regole PCB. Conservati i default e la modalità precedente.

`PrototypeRoutingOptions(suggest_strip_cuts=True, allow_wired_strip_cuts=True)` abilita la nuova modalità, anche per stripboard già cablate. Prima si uniscono i contatti non modificabili e i fili manuali; poi si valutano in ordine deterministico gli archi di rame delle stripboard standard. Un arco che unirebbe etichette elettriche incompatibili viene proposto come taglio. I tagli precedenti restano invariati. Topologie personalizzate `groups` non vengono modificate. Se un corto è causato da una connessione fissa, o si supera `max_new_cuts` (default 100, max 5000), non si procede. Verifica finale prima/dopo routing. `pair_budget` da 1 a 300000. Non ottimizzazione globale, non verifica del rame fisico o della larghezza del taglio. I fili preesistenti restano dichiarati, non sono tagliati o rimossi fisicamente.

```python
from forma.domain.prototyping import PrototypeRoutingOptions
from forma.services.prototype_routing import route_prototype, approve_prototype
opts = PrototypeRoutingOptions(suggest_strip_cuts=True, allow_wired_strip_cuts=True)
proposal = route_prototype(project, recipe, opts)
# Dopo revisione esplicita da parte dell'utente:
if proposal['status'] == 'complete':
    approved = approve_prototype(project, recipe, opts, proposal['approval_token'], confirmed=True)
```

Il token SHA-256 lega progetto, ricetta, opzioni e risultato. Non è autenticazione né firma: serve a rilevare incoerenze, non ad autorizzare accessi. `approve_prototype` ricalcola e restituisce il report aggiornato; non muta progetto o ricetta, non salva nel database. Proposta parziale richiede anche `allow_partial=True`. API `POST /api/schematic/prototype/approve`, con project, recipe, options, approval_token, confirmed e allow_partial. Il pannello salva solo la ricetta locale, dopo ricalcolo e controllo dello snapshot. Il browser non è stato testato.

Esempio `examples/approved-routing-demo`: 3 basette, 16 pin, 8 reti; conservati 2 fili e 1 taglio, aggiunti 5 fili e 1 taglio. Approvazione ricalcolata. Nessun percorso 3D, prova fisica o simulazione elettronica. PCB ibridi e persistenza delle ricette ancora da integrare.
