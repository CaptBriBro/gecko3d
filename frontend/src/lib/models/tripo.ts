/** Tipi delle rotte /api/tripo: rispecchiano mimir tripo3d (nessun URL firmato arriva al browser). */
export type TripoView='front'|'left'|'back'|'right';
export type TripoConnection='scollegato'|'attesa_browser'|'collegato'|'errore';
export interface TripoSettings {versione_modello:string|null;texture:boolean;pbr:boolean;qualita_texture:'fast'|'standard'|'detailed'|'extreme';qualita_geometria:'standard'|'detailed';limite_facce:number|null;quad:boolean;orientamento:'default'|'align_image';lato_reale_mm_predefinito:number;importa_automaticamente:boolean;host_storage_ammessi:string[]}
export interface TripoStatus {stato:TripoConnection;errore:string|null;url_login:string|null;login_ricordato:boolean;tool:string[];settings?:TripoSettings}
export interface TripoPlan {id:string;tipo:'generazione'|'texture'|'pbr'|'download'|'export';tool:string;opzioni:Record<string,unknown>;ignorate:string[];viste:TripoView[];impronte:string[];riferimento:string|null;saldo:number|null;costo:boolean;nome?:string}
export interface TripoTask {id:string|null;stato:string;avanzamento:number|null;nome:string;tipo:string|null;creato:string|number|null;scade:string|number|null;crediti:number|null;pronto:boolean;in_attesa:boolean;ha_anteprima:boolean;errore:string|null;importato?:boolean}
export interface TripoLibraryPage {voci:TripoTask[];prossimo:string|number|null}
