/** Shared CSV serialization; protects spreadsheet formula injection. */
export class Csv {
 static cell(value:unknown){let s=String(value??'');if(/^[\s]*[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'}
 static blob(rows:unknown[][]){return new Blob(['\ufeff'+rows.map(r=>r.map(Csv.cell).join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'})}
}
