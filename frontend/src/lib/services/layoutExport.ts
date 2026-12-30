import type {LayoutReport} from '$lib/models/layout';
import {download} from './api';
import {Csv} from './csv';
export class LayoutExport {
 static json(plan:LayoutReport){download(new Blob([JSON.stringify(plan,null,2)],{type:'application/json'}),'forma-layout.json')}
 static csv(plan:LayoutReport){
  const rows=[['Rete','Origine','Destinazione','Tipo','Stato','Percorso mm','Taglio mm'],...plan.connections.map(c=>[c.net,c.start_label,c.end_label,c.kind,c.status,c.length_mm,c.cut_length_mm])];
  download(Csv.blob(rows),'forma-connessioni.csv');
 }
}
