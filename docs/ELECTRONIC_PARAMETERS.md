# CAD/ECAD Parametric Bridge — v2.19.0-dev.5

Il ponte consente a una formula assembly di combinare quote di istanze CAD con quote nominali di componenti elettronici associati a istanze ECAD. È un collegamento unidirezionale, in millimetri, non un sistema generale di vincoli.

## Sorgenti e modello
- ID esatto dell'istanza elettronica (`Project.instances[].id`), non label o nome del componente.
- `dimension`: `width`, `length`, `height` o `pcb_thickness`. Queste sono le quote del componente nel suo sistema locale, non dell'ingombro orientato o del carrier; nessuna rotazione, posa o deduzione di tolleranze.
- Il componente deve essere marcato `verified` nel progetto. Questa è una conferma dei dati nel progetto, non una certificazione indipendente del datasheet o del componente fisico.
- Il backend salva `component_id` e `captured_value`. I valori eventualmente inviati dal client sono rimpiazzati dal valore canonico quando si crea il link. L'importazione JSON non è un confine di autenticazione; il confronto con l'ECAD corrente individua snapshot obsoleti.
- Le formule esistenti e i link affini mantengono lo schema precedente. I nuovi alias non sono leggibili da versioni precedenti del software.

## Python
```python
support = cad.assembly_instance('Support')
allowance = cad.assembly_instance('Allowance')
support.link_formula('m1_width', 'pcb + battery + gap', {
    'pcb': dict(electronic_instance='board', dimension='width'),
    'battery': dict(electronic_instance='cell', dimension='width'),
    'gap': (allowance, 'm1_width'),
})
print(cad.electronic_parameter_status())
# Dopo avere modificato e salvato le quote ECAD:
print(cad.refresh_electronic_parameters())
```
Il report contiene `instance`, `parameter`, `alias`, `electronic_instance`, `dimension`, `captured_value`, `current_value`, `stale` ed eventuale `error`. Il refresh agisce su tutti i link ECAD, non solo sull'istanza selezionata. Le modifiche ECAD precedenti al refresh sono operazioni distinte: in caso di fallimento restano presenti nella bozza obsoleta. Il refresh è atomico in memoria rispetto al progetto di ingresso.

## Comandi strutturati
`assembly_parameter_link` nel servizio template, con `link={expression, sources}`. Ogni alias CAD conserva `source_instance` e `source_parameter`; ogni alias ECAD usa `electronic_instance` e `dimension`. `assembly_electronic_refresh` non richiede altri parametri. Il percorso API template e quello LLM condividono il servizio. Il controllo HTTP non è stato eseguito. Nel pannello collegamenti si aggiungono sorgenti ECAD in modalità formula; il pulsante aggiorna tutti i link; la build Svelte non è verificata.

## Stato obsoleto, errori e recupero
I vecchi valori restano memorizzati per consentire il caricamento e il salvataggio delle bozze. Un aggiornamento meccanico ordinario può usare gli snapshot precedenti; la rigenerazione ECAD è esplicita. Il refresh legge tutti i valori prima della propagazione, rifiuta sorgenti mancanti/non confermate/sostituite, e non sovrascrive parti modificate manualmente. Le dipendenze meccaniche sono valutate in ordine topologico. Se una formula o un solido dipendente diventa invalido, nessuna delle modifiche candidate viene restituita. Per una sorgente sostituita, scollegare il parametro e creare la nuova formula; lo scollegamento mantiene l'ultimo valore.

Le esportazioni STL/STEP con `Project` completo sono bloccate quando esiste un alias ECAD obsoleto, anche se la parte selezionata è indipendente. Gli export legacy senza Project non riconoscono questo stato. Per un progetto con ricetta spaziale, ricalcolare prima i parametri ECAD e poi il piano spaziale; il ponte non genera automaticamente contenitori, cablaggi o verifiche di interferenza CAD/ECAD. Non garantisce fabbricabilità né sicurezza elettrica.

## Esempio riproducibile
`PYTHONPATH=backend python examples/electronic-parameter-demo/generate.py` dalla root con dipendenze installate. Quote sintetiche confermate nel progetto di esempio, non misure di hardware reale. Tre parti CAD: Allowance 4→4, Support 34→46 e Dependent 17→23 mm. Il kit contiene progetti JSON prima, obsoleto e dopo il refresh, sei STL, sei STEP e misure effettive. I sei STEP sono reimportati e verificati. Vedi rapporto di verifica per l'ambiente usato.
