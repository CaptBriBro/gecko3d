# Planar Reference Repair — dev.11

Per un’estrusione associativa autonoma attiva il comando `face_rebind` sostituisce esplicitamente il riferimento alla faccia. Non cambia la lavorazione, il suo ID, il profilo, la profondità o l’ordine. La nuova faccia e `x_dir` (se specificato) definiscono la nuova origine e l’orientamento dello sketch; senza `x_dir` si usa il frame locale predefinito del kernel. Non è un sistema di identità topologica universale.

## GUI sperimentale
Nel workbench CAD aprire **Ripara riferimento faccia**, scegliere corpo e lavorazione, visualizzare la geometria precedente alla lavorazione, selezionare un punto interno a una faccia piana. Verificare la rigenerazione completa e applicare esplicitamente. La preview del prefisso è indipendente dalla mesh finale: il foro potrebbe aver già rimosso la superficie originale. Il backend rifiuta punti esterni, facce non planari/ambigue, prefissi invalidi e risultati non validi. Una modifica del progetto o della selezione invalida l’anteprima locale. La GUI non è stata compilata o testata nel browser.

## API condivisa
`POST /cad/face/rebind/preview` con `{project, object_id, feature_id}` restituisce una mesh del prefisso, non un progetto da salvare. `POST /cad/mechanical` con `{project, command:{kind:'face_rebind', object_id, feature_id, face:{point,normal,x_dir?}}}` restituisce `MechanicalResult` con la copia validata. Coordinate mondo in mm, normale esterna. Il servizio non scrive nel DB. Anche la console Python e i comandi LLM strutturati usano lo stesso servizio; la selezione deve essere confermata dall’utente, non indovinata.

## Limiti
Solo estrusioni associative autonome attive, scala unitaria. Non ripara automaticamente giunti, sportelli, corpi gestiti o riferimenti multipli; se un’altra lavorazione resta invalida, la riparazione singola viene rifiutata. La selezione non costituisce una prova fisica. Eventuali dipendenze spaziali richiedono verifica e rigenerazione esplicita. Nessuna transazione DB o garanzia di persistenza. Esempio riproducibile in `examples/face-rebind-demo`.
