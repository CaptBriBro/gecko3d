import type {ManufacturingReport} from '$lib/models/manufacturing';
import {download} from './api';
import {Csv} from './csv';
export class ManufacturingExport {
 static csv(report:ManufacturingReport){const rows:unknown[][]=[['Componente','Quantità','Riferimenti','Fonte','Verificato'],...report.bom.map(b=>[b.name,b.quantity,b.references.join(', '),b.source,b.verified?'Sì':'No'])];download(Csv.blob(rows),'forma-bom.csv')}
 static json(report:ManufacturingReport){download(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}),'forma-assembly-report.json')}
 static text(report:ManufacturingReport){const lines=[report.project_name,`Revisione: ${report.revision} · ${report.method}`,'PIANO PRELIMINARE — NON CERTIFICATO PER LA PRODUZIONE','',...report.steps.flatMap(s=>[s.title,s.instruction,'']),'ANOMALIE',...report.issues.map(i=>`${i.severity.toUpperCase()} ${i.code}: ${i.message}`),'','CONNESSIONI',...report.connections.map(c=>`${c.net}: ${c.start_label} → ${c.end_label} | ${c.status} | ${c.cut_length_mm??'—'} mm`)];download(new Blob([lines.join('\n')],{type:'text/plain;charset=utf-8'}),'forma-montaggio.txt')}
}
