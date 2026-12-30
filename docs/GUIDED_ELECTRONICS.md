# Elettronica guidata — v2.23-dev.6

Da **Inizia qui → Aggiungi e collega componenti**, si può costruire progressivamente uno schema logico senza aprire l'editor tecnico.

## 1. Scegli e inserisci un componente

Apri «Aggiungi componenti». Le definizioni già nel progetto sono disponibili subito; «Mostra componenti della libreria» carica la libreria personale e il catalogo dimostrativo locale. Cerca per nome, leggi dimensioni e numero di contatti. Le definizioni del progetto hanno precedenza sulla libreria, che ha precedenza sul catalogo. Non viene sostituita alcuna definizione esistente. Gli esempi non sono datasheet certificati; confronta i dati con il componente reale.

Viene proposta una posizione a destra degli ingombri esistenti, con 5 mm nominali di distanza; se non ci sono componenti, il centro è (0,0). Nelle opzioni facoltative puoi modificare X, Y e rotazione 0/90/180/270°. Il controllo client richiede almeno 1 mm di separazione tra rettangoli nominali (non è una verifica di collisione 3D). «Controlla il componente» prepara una bozza, valida le definizioni nuove attraverso il servizio libreria (incluso l'eventuale riferimento STEP), esegue il controllo ERC sul candidato e mostra la pianta nominale. Conferma l'inserimento solo dopo avere verificato specifiche e posizione. La proposta non modifica il progetto, non crea cavi e non alimenta nulla. L'inserimento esplicito modifica il progetto in memoria; usa Salva progetto per renderlo persistente.

## 2. Crea o estendi un collegamento

Apri «Aggiungi o estendi un collegamento». Scegli fra due contatti liberi e aggiunta di un contatto a una rete già presente. Per estendere una rete, selezionala e leggi i contatti che ne fanno parte; seleziona un ulteriore contatto libero. La bozza conserva ID, nome, colore e contatti precedenti. Non unisce reti, non sposta contatti già utilizzati e non assegna i pin automaticamente. Controlla la proposta mediante il servizio ERC, leggi errori e avvertenze, conferma. Un errore ERC blocca l'inserimento, anche se riguarda una parte preesistente del circuito. Un cambiamento del progetto o della selezione rende obsoleta la proposta. L'applicazione usa il confronto CAS dello store locale. Non è un sistema di autorizzazione server o di commit automatico al database.

## Limiti da conoscere

Questo percorso è per schemi planari semplici. Progetti spaziali, carrier, quote Z, assemblaggi e alcuni riferimenti fisici CAD già generati sono rimandati agli strumenti completi per non alterare dipendenze. Non ricalcola contenitori né routing PCB/millefori, non garantisce compatibilità elettrica o distanza fisica reale. Un esito senza errori ERC non certifica un circuito. Verifica alimentazione, correnti, pin, isolamento, ingombri e layout prima di costruire; non alimentare un circuito sulla base di questa sola verifica. Il nuovo GLB demo è una rappresentazione di riferimento del motore di assemblaggio, non un modello di produzione. La demo conserva le avvertenze su specifiche non confermate e 11 incroci/vicinanze tra fili.

## Esempio locale riproducibile

Nel repository: `cd frontend && npm run test:workflow`, `cd .. && node examples/guided-electronics-demo/generate.cjs`, `PYTHONPATH=backend python examples/guided-electronics-demo/verify.py`. Le cinque bozze JSON usano le vere funzioni TS: circuito iniziale, inserimento sensore, estensione GND, corto intenzionale e candidato finale con GND e 3V3 estese. Il caso finale ha tre componenti e quattro reti, due reti a tre contatti. Il caso di corto è unicamente un test negativo, non utilizzare come schema. Il GLB `assembly-reference.glb` è in metri (1000 mm/unità), con 21 mesh reimportate; i rapporti conservano le limitazioni. Nessun dispositivo reale è stato collegato.

## Stato delle verifiche

82 test Node e 36 backend mirati superati. Non ancora compilati o collaudati i componenti Svelte nel browser: Vite manca, SQLModel reale non disponibile. Nessun deployment. La selezione di superfici derivate nel DAG non è stata implementata in questo incremento; resta prioritaria, con verifica persistente dell'impronta della geometria di ingresso.
