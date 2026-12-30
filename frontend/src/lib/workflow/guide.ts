import {needsMesh,parseGraph} from './graph';
import type {WorkflowPlan,WorkflowRequest,WorkflowReview} from '../models/unified';
export const TEMPLATES=[
 {id:'shell',title:'Svuota un modello 3D',description:'Crea una parete interna, controlla il guscio e prepara un file per la stampa.',requiresMesh:true},
 {id:'tube',title:'Crea un tubo curvo',description:'Parti da una tubazione di esempio e modifica diametro, spessore e percorso.',requiresMesh:false},
 {id:'grid',title:'Svuota e trafora un modello',description:'Crea il guscio, scegli una superficie e applica una griglia.',requiresMesh:true},
 {id:'opening',title:'Crea un foro o una finestra',description:'Scegli una parete del guscio, forma e dimensioni dell’apertura.',requiresMesh:true},
 {id:'analysis',title:'Controlla un modello per la stampa',description:'Individua zone sottili e possibili sbalzi. Non modifica il modello.',requiresMesh:true}
] as const;
export type TemplateId=typeof TEMPLATES[number]['id'];
/** Explicit sample values, never inferred from an unknown object. */
export function template(id:TemplateId):{instruction:string;plan:WorkflowPlan}{
 switch(id){
 case 'shell':return {instruction:'Esempio: guscio con parete 3 mm, risoluzione 1 mm, analisi e preparazione stampa. Verificare scala, quote e piatto.',plan:{message:'Guscio, controllo e stampa',steps:[{id:'shell',title:'Svuota il modello',asset_from:'root',action:{kind:'shell',options:{wall_mm:3,pitch_mm:1}}},{id:'analysis',title:'Controlla il guscio',asset_from:'shell',action:{kind:'manufacturing_analysis',options:{voxel_mm:1,minimum_thickness_mm:3}}},{id:'print',title:'Prepara il file di stampa',asset_from:'shell',after:['analysis'],action:{kind:'print_job',options:{bed_mm:[220,220,250],build_axis:'+z'}}}]}};
 case 'tube':return {instruction:'Esempio di tubo curvo: diametro interno 4 mm, parete 2 mm, raggio 10 mm. Verificare quote.',plan:{message:'Tubazione curva',steps:[{id:'tube',title:'Crea il tubo',action:{kind:'bent_tube',options:{points_mm:[[0,0,0],[30,0,0],[30,30,0]],inner_diameter_mm:4,wall_mm:2,bend_radius_mm:10,separation_mm:2}}}]}};
 case 'grid':return {instruction:'Esempio da adattare: guscio 3 mm, voxel 0,6 mm; regione 30 × 30 mm, passo 8 mm. Selezionare la superficie reale dopo il guscio.',plan:{message:'Guscio con griglia',steps:[{id:'shell',title:'Svuota il modello',asset_from:'root',action:{kind:'shell',options:{wall_mm:3,pitch_mm:.6}}},{id:'grid',title:'Scegli la superficie da traforare',asset_from:'shell',surface_required:true,action:{kind:'surface_grid',options:{width_mm:30,height_mm:30,front_mm:3,depth_mm:14,voxel_mm:.6,pitch_mm:8,web_mm:2,border_mm:2,pattern:'square'}}}]}};
 case 'opening':return {instruction:'Esempio da adattare: apertura 12 × 8 mm su un guscio già cavo. Confermare la scala, selezionare la parete e verificare il margine.',plan:{message:'Foro o finestra su un guscio',steps:[{id:'opening',title:'Scegli la parete e crea un’apertura',asset_from:'root',surface_required:true,action:{kind:'surface_opening',options:{shape:'rectangle',width_mm:12,height_mm:8,front_mm:3,depth_mm:15,voxel_mm:.5,border_mm:3}}}]}};
 case 'analysis':return {instruction:'Esempio: controllo spessori e supporti, risoluzione 1 mm e spessore richiesto 3 mm. Adattare al processo.',plan:{message:'Controllo di producibilità',steps:[{id:'analysis',title:'Controlla il modello',asset_from:'root',action:{kind:'manufacturing_analysis',options:{voxel_mm:1,minimum_thickness_mm:3}}}]}};
 }
}
export function guide(raw:string,instruction:string,hasAsset:boolean,review:WorkflowReview|null,approvedPrefix=0){
 const plan=parseGraph(raw).plan;const total=plan?.steps.length??0;const approved=review?.approved_count??approvedPrefix;
 if(!raw.trim())return {stage:1,total,approved:0,text:'Scegli un esempio oppure descrivi cosa vuoi costruire.',canReview:false};
 if(!plan)return {stage:2,total,approved:0,text:'Il piano contiene errori. Apri gli strumenti avanzati per correggerlo o genera una nuova proposta.',canReview:false};
 if(!total)return {stage:2,total,approved:0,text:'Rispondi alle domande del piano prima di continuare.',canReview:false};
 if(!instruction.trim())return {stage:1,total,approved:0,text:'Scrivi una breve descrizione di quello che vuoi ottenere.',canReview:false};
 if(!hasAsset&&plan.steps.some(s=>needsMesh(s.action.kind)&&s.asset_from==='root'))return {stage:1,total,approved:0,text:'Seleziona un modello 3D di partenza. Se non ne hai uno, importalo prima nel workbench Organic.',canReview:false};
 if(plan.steps[approved]?.surface_required&&!plan.steps[approved].surface_source)return {stage:2,total,approved,text:'Seleziona la lavorazione, apri il modello di partenza o quello precedente e scegli la superficie. Salva le modifiche, poi ripeti il controllo.',canReview:false};
 if(!review)return {stage:2,total,approved,text:'Controlla le dimensioni, poi premi Calcola e controlla.',canReview:true};
 if(review.complete)return {stage:4,total,approved,text:'Tutte le lavorazioni sono approvate. Puoi salvare o scaricare il kit.',canReview:true};
 if(review.next?.review.blockers.length)return {stage:3,total,approved,text:'Il controllo ha trovato un problema. Leggi il motivo, modifica i parametri e ripeti il controllo.',canReview:true};
 return {stage:3,total,approved,text:'Esamina il risultato e le avvertenze. Approva solo se corrispondono al tuo obiettivo.',canReview:true};
}
/** Use the existing next-node preview API with a verified prefix, without altering approvals. */
export function previewRequest(request:WorkflowRequest,review:WorkflowReview,id:string){
 const i=request.plan.steps.findIndex(s=>s.id===id);if(i<0)throw Error('Lavorazione non trovata.');
 const record=i<review.approved_count?review.completed[i]:i===review.approved_count?review.next:null;
 if(!record||record.id!==id||record.review.output!=='asset'||record.review.blockers.length)throw Error('Anteprima 3D non disponibile per questa lavorazione.');
 if(request.approved.length!==review.approved_count||review.completed.some((n,j)=>n.approval_hash!==request.approved[j]))throw Error('Il controllo non è più aggiornato.');
 return {request:{...request,approved:request.approved.slice(0,i)},hash:record.approval_hash};
}
/** Friendly labels for common operations; leave underlying parameter names and values unchanged. */
export function simpleField(kind:string,key:string):{label:string;help:string}|null{
 if(kind==='surface_opening'){const fields:Record<string,{label:string;help:string}>={shape:{label:'Forma dell’apertura',help:'Rettangolare per finestre e accessi; ellittica per fori tondi o ovali.'},width_mm:{label:'Larghezza del foro (mm)',help:'Per un foro rotondo usa la stessa misura in larghezza e altezza.'},height_mm:{label:'Altezza del foro (mm)',help:'Misura nella direzione verticale della superficie scelta.'},border_mm:{label:'Margine di materiale (mm)',help:'Lascia materiale vicino ai bordi e alle zone non compatibili.'},front_mm:{label:'Spazio verso l’esterno (mm)',help:'Profondità massima di ricerca della prima parete verso l’esterno.'},depth_mm:{label:'Profondità massima (mm)',help:'Deve raggiungere il vano interno; il motore taglia soltanto la prima parete.'}};if(fields[key])return fields[key];}

 if(kind==='shell'&&key==='pitch_mm')return {label:'Precisione della ricostruzione (mm)',help:'Valori più piccoli riproducono più dettagli, ma richiedono più calcolo.'};
 const fields:Record<string,{label:string;help:string}>={wall_mm:{label:'Spessore della parete (mm)',help:'Quanto materiale lasciare tra interno ed esterno.'},inner_diameter_mm:{label:'Diametro interno del tubo (mm)',help:'Larghezza del passaggio libero, senza le pareti.'},bend_radius_mm:{label:'Raggio della curva (mm)',help:'Un raggio maggiore rende la curva più dolce.'},minimum_thickness_mm:{label:'Spessore minimo da controllare (mm)',help:'Segnala le zone potenzialmente troppo sottili rispetto a questo valore.'},voxel_mm:{label:'Precisione del controllo (mm)',help:'Dimensione della griglia di calcolo. Un valore più piccolo richiede più tempo.'},bed_mm:{label:'Spazio utile della stampante (X, Y, Z in mm)',help:'Inserisci le dimensioni utilizzabili indicate dal produttore della stampante.'},build_axis:{label:'Direzione di stampa',help:'Scegli quale asse del modello deve essere rivolto verso l’alto.'},points_mm:{label:'Punti del percorso (X, Y, Z in mm)',help:'Il tubo passa attraverso questi riferimenti; il raggio raccorda le curve.'}};
 return fields[key]??null;
}
