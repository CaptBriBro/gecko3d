# Da foto a modello 3D con Tripo (v2.23-dev.16)

Guida per chi parte da zero. Serve un account su Tripo (servizio esterno a pagamento, a crediti).

## 1. Collegare l'account (una volta)
1. Nella barra in alto apri il menù **Tripo 3D** e scegli **Da una foto** (oppure **Accesso e impostazioni Tripo**). Anche **Da foto…**, nella colonna a sinistra, porta qui.
2. Premi **Collega account Tripo**: si apre la pagina di login di Tripo. Accedi e torna su Forma.
3. Il login viene **ricordato** su questo computer (file privato `data/tripo-auth/oauth.json`). **Esci e dimentica il login** lo cancella.

## 2. Creare un modello dalle foto
1. Scheda **Nuovo da foto**: metti la foto **Fronte** (obbligatoria). Sinistra, Retro e Destra sono facoltative ma migliorano le parti nascoste.
   Consigli: oggetto intero, sfondo neutro, luce uniforme, stessa distanza per tutte le viste.
2. **Prepara generazione**: Forma mostra cosa verrà inviato (foto, versione, texture, PBR…), le opzioni che il server non prevede e il saldo crediti. Finora non è partito nulla.
3. **Approva ed esegui una volta**: le foto vengono caricate e la generazione parte. Lo stato si aggiorna da solo; puoi continuare a lavorare.

## 3. Importare nel progetto
1. A modello pronto: **Importa il modello nel progetto** (o dalla scheda **I miei modelli Tripo**, che mostra anche i modelli fatti su Tripo Studio).
2. Inserisci la **misura reale del lato più lungo** in millimetri (es. vaso alto 12 cm → 120). Il modello di Tripo non ha unità: questa misura rende giusti pareti, vani e fori.
3. Se Tripo consegna il file da uno storage nuovo, Forma chiede di approvarlo (una volta, poi lo ricorda).

## 4. Usarlo nella scena e scavarci dentro
1. **Aggiungi alla scena 3D** (nel banco o con **＋** nell'elenco GLB di Studio3D). Selezionalo e usa sposta/ruota; annulla/ripeti funzionano.
2. Per scavare: nel banco **Modelli 3D organici**, con il modello selezionato, usa **Guscio** (parete in mm), **Vani per componenti** (schede, batterie, distanziali), **Canali** (tubi), **Porte** e **Fissaggi**. Ogni passaggio salva una nuova versione; l'originale resta intatto.
3. In Studio3D premi **⤓** sul modello in scena per passare all'ultima versione scavata (mai automatico).

## Impostazioni ricordate
Texture, PBR, qualità, dimensione reale proposta, opzioni avanzate (versione modello, qualità geometria, limite facce, orientamento, quad) e storage approvati: `data/tripo-settings.json`, salvate a ogni modifica.

## Limiti dichiarati
- Ogni generazione, texture o esportazione consuma crediti Tripo e invia le foto al servizio.
- I nomi e gli schemi dei tool MCP di Tripo non sono pubblici: la mappatura segue la REST v3 documentata ed è validata con lo schema live prima di ogni invio. **Non è stata provata contro un account reale** in questa versione (vedi verifiche).
- `quad` produce FBX: non importabile come GLB.
- I GLB in scena sono riferimento visivo: non entrano negli export B-rep/STEP né nel controllo interferenze CAD. La stampa dei derivati resta nel banco organico.
- Terminale per esperti: `python -m tripo3d.cli --ricorda` (comandi `schema`, `call`, `genera`, `elenco`, `importa`).
