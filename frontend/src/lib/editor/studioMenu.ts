import type { CadObject, Project } from '../models/project';
import type { FaceKind } from '../models/face';
import { MAX_SCENE_OBJECTS, SCENE_FULL } from '../models/limits';
import { feature, type BodyTimeline, type FeatureKind, type Point, type Profile } from '../models/parametric';

export type TransformMode = 'select' | 'translate' | 'resize' | 'rotate' | 'scale';
export type ModifierKind = Exclude<FeatureKind, FaceKind | 'face_coupling' | 'face_joint' | 'feature_pattern'>;

export function resolveEntityId(meshId: string): string {
  const sep = meshId.indexOf('::');
  return sep === -1 ? meshId : meshId.slice(0, sep);
}

export function degToRad(deg: number): number {
  return (deg * Math.PI) / 180;
}

export function radToDeg(rad: number): number {
  return (rad * 180) / Math.PI;
}

export type StudioToolId =
  | 'inspector'
  | 'timeline'
  | 'sketch'
  | 'face-attach'
  | 'face-fastener'
  | 'face-grid'
  | 'face-opening'
  | 'face-hatch'
  | 'face-sketch'
  | 'face-couple'
  | 'face-measure'
  | 'face-rebind'
  | 'joints'
  | 'mechanisms'
  | 'mech-single'
  | 'mech-combined'
  | 'mech-modifiers'
  | 'mech-gear'
  | 'mech-motor-mount'
  | 'mech-iris'
  | 'mech-drive'
  | 'mech-box-closure'
  | 'mech-split'
  | 'mech-fastener'
  | 'mech-mount-hatch'
  | 'mech-couple-boxes'
  | 'nest-modular'
  | 'nest-advanced'
  | 'nest-tower'
  | 'nest-outworld'
  | 'nest-tube'
  | 'nest-adapter'
  | 'nest-door'
  | 'nest-key'
  | 'nest-vent'
  | 'nest-plug'
  | 'track-coaster'
  | 'track-train'
  | 'track-waterslide'
  | 'track-car'
  | 'track-aquatic'
  | 'castle-quick'
  | 'castle-bricks'
  | 'castle-structures'
  | 'castle-layout'
  | 'guide-terrarium'
  | 'terrarium-builder'
  | 'terrarium-drawers'
  | 'terrarium-habitat'
  | 'terrarium-electronics'
  | 'terrarium-tub'
  | 'terrarium-lid'
  | 'terrarium-legs'
  | 'terrarium-place'
  | 'scenery-hill'
  | 'scenery-cave'
  | 'scenery-tree'
  | 'scenery-village'
  | 'scenery-paving'
  | 'scenery-bench'
  | 'scenery-lamp'
  | 'scenery-fountain'
  | 'scenery-prop'
  | 'scenery-mouse'
  | 'scenery-scenario'
  | 'robot-arm'
  | 'robot-turntable'
  | 'robot-walker'
  | 'robot-drone'
  | 'guide-track'
  | 'guide-castle'
  | 'guide-brick'
  | 'templates'
  | 'assembly-classes'
  | 'enclosure'
  | 'interferences'
  | 'python'
  | 'quick-box'
  | 'quick-case'
  | 'quick-elec'
  | 'projects'
  | 'quickstart'
  | 'electronics'
  | 'firmware'
  | 'firmware-parts'
  | 'schematic'
  | 'layout'
  | 'smart'
  | 'assembly'
  | 'library'
  | 'datasheet'
  | 'organic'
  | 'tripo-generate'
  | 'tripo-views'
  | 'tripo-library'
  | 'tripo-settings'
  | 'manufacturing'
  | 'unified'
  | 'assistant'
  | 'design';

export type StudioActionId =
  | 'save'
  | 'new-demo'
  | 'export-stl'
  | 'export-step'
  | 'add-box'
  | 'add-cylinder'
  | 'add-sphere'
  | 'add-cone'
  | 'add-tube'
  | 'add-parametric'
  | 'generate-enclosure'
  | 'cut-list'
  | 'view-fit'
  | 'view-iso'
  | 'view-top'
  | 'view-front'
  | 'view-right';

export type StudioToggleId =
  | 'face-mode'
  | 'show-assembly'
  | 'highlight-interferences'
  | 'show-grid'
  | 'show-outliner'
  | 'show-inspector'
  | 'show-code';

export type CameraPreset = 'iso' | 'top' | 'front' | 'right' | 'fit';

export type MenuItem =
  | { kind: 'separator' }
  | { kind: 'heading'; label: string }
  | { kind: 'tool'; id: StudioToolId; label: string; hint?: string; shortcut?: string; expert?: boolean }
  | { kind: 'action'; id: StudioActionId; label: string; hint?: string; shortcut?: string; expert?: boolean }
  | { kind: 'toggle'; id: StudioToggleId; label: string; hint?: string; shortcut?: string; expert?: boolean };

export interface MenuGroup {
  id: string;
  label: string;
  items: MenuItem[];
}

export const WIDE_TOOLS: ReadonlySet<StudioToolId> = new Set<StudioToolId>([
  'projects',
  'quickstart',
  'electronics',
  'firmware',
  'firmware-parts',
  'schematic',
  'layout',
  'smart',
  'assembly',
  'library',
  'datasheet',
  'organic',
  'tripo-generate',
  'tripo-views',
  'tripo-library',
  'tripo-settings',
  'manufacturing',
  'unified',
  'assistant',
  'design'
]);

export const FACE_PICK_TOOLS: ReadonlySet<StudioToolId> = new Set<StudioToolId>([
  'face-attach',
  'face-fastener',
  'face-grid',
  'face-opening',
  'face-hatch',
  'face-sketch',
  'face-couple'
]);

export const TOOL_META: Record<StudioToolId, { title: string; subtitle: string }> = {
  inspector: { title: 'Proprietà', subtitle: 'Oggetto selezionato e azioni rapide' },
  timeline: { title: 'Timeline parametrica', subtitle: 'Lavorazioni ordinate del corpo' },
  sketch: { title: 'Schizzo 2D', subtitle: 'Disegna un profilo XY ed estrudilo' },
  'face-attach': { title: 'Lavorazioni su faccia', subtitle: 'Seleziona una faccia piana nel 3D' },
  'face-fastener': { title: 'Sede magnete / vite', subtitle: 'Magnete, inserto, dado o lamatura su faccia' },
  'face-grid': { title: 'Griglia parametrica', subtitle: 'Foratura a pattern su una parete piana' },
  'face-opening': { title: 'Apertura rettangolare', subtitle: 'Finestra o passaggio orientato su faccia' },
  'face-hatch': { title: 'Sportello / Cartuccia', subtitle: 'Pannello scorrevole o cartuccia su faccia' },
  'face-sketch': { title: 'Sketch associativo su faccia', subtitle: 'Profilo vincolato alla faccia scelta' },
  'face-couple': { title: 'Accoppia due facce', subtitle: 'Giunzione coordinata tra due solidi' },
  'face-measure': { title: 'Misura facce planari', subtitle: 'Distanze e angoli tra facce' },
  'face-rebind': { title: 'Ripara riferimento faccia', subtitle: 'Ricollega lavorazioni su facce spostate' },
  joints: { title: 'Giunzioni tra pezzi', subtitle: 'Incastri, code di rondine e cerniere' },
  mechanisms: { title: 'Catalogo oggetti e modificatori', subtitle: 'Oggetti singoli, combinati e modificatori su scena' },
  'mech-single': { title: 'Oggetti singoli', subtitle: 'Ingranaggi, flange, tappi, raccordi e cornici' },
  'mech-combined': { title: 'Oggetti combinati', subtitle: 'Iride, trasmissioni, scatole, porte e formicai' },
  'mech-modifiers': { title: 'Modificatori su oggetti esistenti', subtitle: 'Sezionamento stampa, sedi e accoppiamenti' },
  'mech-gear': { title: 'Ingranaggio / cremagliera', subtitle: 'Oggetto singolo · ruota dentata o cremagliera' },
  'mech-motor-mount': { title: 'Flangia motore', subtitle: 'Oggetto singolo · piastra forata per motore' },
  'mech-iris': { title: 'Iride (kit meccanico)', subtitle: 'Oggetto combinato · anelli, lamelle e corsa live' },
  'mech-drive': { title: 'Trasmissioni e attuatori', subtitle: 'Oggetto combinato · riduttori, cinghie, vite…' },
  'mech-box-closure': { title: 'Scatola e chiusure parametriche', subtitle: 'Oggetto combinato · snap, cerniera, flangia…' },
  'mech-split': { title: 'Sezionamento per stampante', subtitle: 'Modificatore · divide un solido esistente con perni' },
  'mech-fastener': { title: 'Sede magnete / vite / inserto', subtitle: 'Modificatore · lavorazione su un corpo esistente' },
  'mech-mount-hatch': { title: 'Sportellino su piastra esistente', subtitle: 'Modificatore · guida scorrevole su un pezzo' },
  'mech-couple-boxes': { title: 'Unisci due scatole esistenti', subtitle: 'Modificatore · passaggio tra due box in scena' },
  'nest-modular': { title: 'Formicaio modulare (labirinto)', subtitle: 'Oggetto combinato · camere, griglia e pareti curve' },
  'nest-advanced': { title: 'Formicaio · editor tecnico completo', subtitle: 'Tutti i parametri avanzati del nido modulare' },
  'nest-tower': { title: 'Formicaio verticale cilindrico', subtitle: 'Oggetto combinato · torre a ripiani' },
  'nest-outworld': { title: 'Arena / Outworld a pannelli', subtitle: 'Oggetto combinato · attacchi, ventilazione e sportello' },
  'nest-tube': { title: 'Portaprovetta', subtitle: 'Oggetto singolo · supporto con flangia e uscita tubo' },
  'nest-adapter': { title: 'Raccordo passante XYZ', subtitle: 'Oggetto singolo · adattatore tra diametri diversi' },
  'nest-door': { title: 'Cartuccia-porta universale', subtitle: 'Oggetto combinato · porticina scorrevole con perno' },
  'nest-key': { title: 'Chiave doppia universale', subtitle: 'Oggetto singolo · giunzione a coda di rondine' },
  'nest-vent': { title: 'Griglia ventilazione', subtitle: 'Oggetto singolo · feritoie con sede rete' },
  'nest-plug': { title: 'Tappo circolare', subtitle: 'Oggetto singolo · chiusura per porte e fori tubo' },
  'track-coaster': { title: 'Montagne russe modulari', subtitle: 'Piste · rotaie, giri della morte, sostegni a traliccio' },
  'track-train': { title: 'Binari per trenino', subtitle: 'Piste · binari a incastro, locomotive e vagoni' },
  'track-waterslide': { title: 'Scivoli d’acqua', subtitle: 'Piste · canali, tubi e torri per biglie e gommoni' },
  'track-car': { title: 'Piste per macchinine', subtitle: 'Piste · corsie, curve paraboliche e rampe' },
  'track-aquatic': { title: 'Percorso acquatico', subtitle: 'Piste · canale stagno con copertura trasparente, pompa e LED' },
  'castle-quick': { title: 'Costruzione rapida del castello', subtitle: 'Castelli · disegna il perimetro, mura e torri in un clic' },
  'castle-bricks': { title: 'Mattoni di pietra', subtitle: 'Castelli · catalogo, disegno del mattone e varianti realistiche' },
  'castle-structures': { title: 'Mura, torri e porte', subtitle: 'Castelli · strutture singole, decori, fossato e impianti' },
  'castle-layout': { title: 'Castello completo', subtitle: 'Castelli · modelli pronti e pianta personalizzata' },
  'guide-terrarium': { title: 'Percorso guidato: terrario', subtitle: 'Terrari e formicai · modello, telaio, pezzi, finestre, luci e sensori, distinta in 6 passi' },
  'terrarium-builder': { title: 'Assembla un terrario', subtitle: 'Terrari e formicai · componi i moduli uno sull’altro, con anteprima dal vivo' },
  'terrarium-drawers': { title: 'Base con cassettiera', subtitle: 'Terrari e formicai · pezzo singolo' },
  'terrarium-habitat': { title: 'Vano terrario', subtitle: 'Terrari e formicai · pezzo singolo con finestre fisse, ante o scorrevoli' },
  'terrarium-electronics': { title: 'Vano elettronica', subtitle: 'Terrari e formicai · pezzo singolo con piastra, ventole e passacavi' },
  'terrarium-tub': { title: 'Vano con vaschetta estraibile', subtitle: 'Terrari e formicai · ciotola di plastica che scorre su guide' },
  'terrarium-lid': { title: 'Coperchio', subtitle: 'Terrari e formicai · pezzo singolo in rete, vetro o legno' },
  'terrarium-legs': { title: 'Supporto con gambe', subtitle: 'Terrari e formicai · pezzo singolo' },
  'robot-arm': { title: 'Braccio robotico', subtitle: 'Robot · base rotante, snodi e pinza attorno a servi veri' },
  'robot-turntable': { title: 'Base rotante', subtitle: 'Robot · disco su sfere mosso da un servo o da un passo-passo' },
  'robot-walker': { title: 'Esapodi e camminatori', subtitle: 'Robot · 4, 6 o 8 zampe con i servi che scegli tu' },
  'robot-drone': { title: 'Telaio per drone', subtitle: 'Robot · attorno a motori, eliche e scheda di volo veri' },
  'terrarium-place': { title: 'Appoggia i tuoi pezzi', subtitle: 'Metti a contatto pezzi e modelli 3D su terrari, colline e piazze' },
  'scenery-hill': { title: 'Colline', subtitle: 'Scenari · forma, piazzole piane, sentiero, alberi' },
  'scenery-cave': { title: 'Grotte e tane', subtitle: 'Scenari · pezzo a sé, anche con il tetto che si toglie' },
  'scenery-tree': { title: 'Alberi', subtitle: 'Scenari · sei tipi, con chioma e tronco a incastro' },
  'scenery-village': { title: 'Piazza e villaggio', subtitle: 'Scenari · pavimento, fontana, panchine, lampioni e alberi insieme' },
  'scenery-paving': { title: 'Pavimenti e strade', subtitle: 'Scenari · ciottoli, lastre, mattoni, curve e incroci' },
  'scenery-bench': { title: 'Panchine', subtitle: 'Scenari · doghe o pietra' },
  'scenery-lamp': { title: 'Lampioni', subtitle: 'Scenari · cavi dentro, con la sede per il LED' },
  'scenery-prop': { title: 'Pezzi a tema', subtitle: 'Scenari · templi, torii, cristalli, tubi, insegne, ponti e cascate' },
  'scenery-mouse': { title: 'Posa con il mouse', subtitle: 'Scenari · scegli un pezzo e clicca dove lo vuoi' },
  'scenery-scenario': { title: 'Scenari pronti', subtitle: 'Scenari · otto temi intorno a trenino, montagne russe o acqua' },
  'scenery-fountain': { title: 'Fontane', subtitle: 'Scenari · vasca vera, acqua e tubo a scelta' },
  'guide-track': { title: 'Percorso guidato: circuito', subtitle: 'Piste · famiglia, forma, altezze, veicolo e stampa in 7 passi' },
  'guide-castle': { title: 'Percorso guidato: castello', subtitle: 'Castelli · stile, perimetro, torri, mattone, impianti, decori e stampa in 8 passi' },
  'guide-brick': { title: 'Percorso guidato: mattone', subtitle: 'Castelli · forma, effetti, varianti e stampa in 5 passi' },
  templates: { title: 'Classi parametriche', subtitle: 'Modelli riutilizzabili e istanze' },
  'assembly-classes': { title: 'Classi di assemblaggio', subtitle: 'Gruppi multicomponente collegati' },
  enclosure: { title: 'Impostazioni contenitore', subtitle: 'Spessori, tolleranze e coperchio' },
  interferences: { title: 'Controllo collisioni', subtitle: 'Interferenze B-rep rilevate' },
  python: { title: 'Console Python', subtitle: 'Automazione locale bpy compatibile' },
  'quick-box': { title: 'Scatola con coperchio', subtitle: 'Generazione guidata di un kit stampabile' },
  'quick-case': { title: 'Contenitore per circuito', subtitle: 'Case guidato con aperture per porte' },
  'quick-elec': { title: 'Componenti e collegamenti', subtitle: 'Inserimento rapido e reti elettriche' },
  projects: { title: 'Progetti e backup', subtitle: 'Apri, crea, importa o esporta .forma.zip' },
  quickstart: { title: 'Percorsi guidati', subtitle: 'Flussi semplificati passo dopo passo' },
  electronics: { title: 'Layout elettronico 2D', subtitle: 'Posizionamento moduli e collegamenti' },
  firmware: { title: 'Programma ESP32', subtitle: 'Scrivi il programma, provalo qui e poi caricalo sulla scheda vera' },
  'firmware-parts': { title: 'Aggiungi LED, sensori e motori', subtitle: 'Componenti che si accendono e si muovono nella simulazione' },
  schematic: { title: 'Schema elettrico', subtitle: 'Simboli a blocchi e netlist condivisa' },
  layout: { title: 'Realizzazione PCB / Millefori', subtitle: 'Percorsi rame, jumper e Gerber' },
  smart: { title: 'Smart Assembly', subtitle: 'Disposizione guidata senza AI' },
  assembly: { title: 'Assemblaggio 3D', subtitle: 'Posa spaziale, STEP e cablaggi' },
  library: { title: 'Libreria componenti', subtitle: 'KiCad, STEP e package riutilizzabili' },
  datasheet: { title: 'Datasheet PDF', subtitle: 'Estrazione guidata evidenze e pin' },
  organic: { title: 'Modelli 3D · GLB', subtitle: 'Archivio, gusci, griglie, aperture e rig' },
  'tripo-generate': { title: 'Genera modello con Tripo3D', subtitle: 'Tripo3D (AI) · da una foto a un modello 3D importabile' },
  'tripo-views': { title: 'Da più viste (Tripo3D)', subtitle: 'Tripo3D (AI) · fronte, sinistra, retro e destra per una forma più fedele' },
  'tripo-library': { title: 'Libreria Tripo3D', subtitle: 'Tripo3D (AI) · i tuoi modelli generati: importa, rifai texture e PBR' },
  'tripo-settings': { title: 'Impostazioni e connessione Tripo3D', subtitle: 'Tripo3D (AI) · accesso, opzioni di generazione e importazione' },
  manufacturing: { title: 'Produzione e BOM', subtitle: 'Distinta materiali e guida al montaggio' },
  unified: { title: 'Workflow guidato (AI)', subtitle: 'Ricette multi-passo CAD, ECAD e Organic' },
  assistant: { title: 'AI Project Designer', subtitle: 'Conversazione e modifiche approvate' },
  design: { title: 'Da PDF a circuito', subtitle: 'Proposta revisionabile da datasheet' }
};

/**
 * One menu for each thing one wants to build, plus Progetto, Modifica and Vista. In a menu: first the easy start,
 * then the pieces, then what completes them. A tool lives in one place; a shortcut elsewhere only where it is needed.
 */
export const STUDIO_MENUS: MenuGroup[] = [
  {
    id: 'project',
    label: 'Progetto',
    items: [
      { kind: 'heading', label: 'I tuoi lavori' },
      { kind: 'tool', id: 'projects', label: 'Apri, crea, fai una copia', hint: 'Tutti i progetti e i backup' },
      { kind: 'action', id: 'save', label: 'Salva', shortcut: 'Ctrl+S' },
      { kind: 'tool', id: 'quickstart', label: 'Da dove comincio?', hint: 'Percorsi guidati, un passo alla volta' },
      { kind: 'action', id: 'new-demo', label: 'Progetto di esempio' },
      { kind: 'heading', label: 'Stampa ed esporta' },
      { kind: 'action', id: 'export-stl', label: 'Esporta STL', hint: 'I pezzi scelti per la stampa 3D' },
      { kind: 'action', id: 'export-step', label: 'Esporta STEP', hint: 'Per altri programmi CAD' },
      { kind: 'tool', id: 'manufacturing', label: 'Lista dei pezzi e montaggio', hint: 'Distinta, materiali e guida' },
      { kind: 'heading', label: 'Assistente AI' },
      { kind: 'tool', id: 'unified', label: 'Lavoro guidato con l’AI', hint: 'Più passi, li approvi tu' },
      { kind: 'tool', id: 'assistant', label: 'Progetta parlando', expert: true },
      { kind: 'tool', id: 'design', label: 'Da PDF a circuito', expert: true }
    ]
  },
  {
    id: 'tracks',
    label: 'Piste',
    items: [
      { kind: 'heading', label: 'Comincia da qui' },
      { kind: 'tool', id: 'guide-track', label: 'Crea una pista passo passo', hint: 'Percorso guidato in 7 passi' },
      { kind: 'heading', label: 'Che pista vuoi?' },
      { kind: 'tool', id: 'track-train', label: 'Trenino', hint: 'Binari a incastro e vagoni' },
      { kind: 'tool', id: 'track-coaster', label: 'Montagne russe', hint: 'Giri della morte e avvitamenti' },
      { kind: 'tool', id: 'track-car', label: 'Macchinine', hint: 'Corsie, curve sopraelevate e rampe' },
      { kind: 'tool', id: 'track-waterslide', label: 'Scivoli d’acqua', hint: 'Canali e tubi per biglie e gommoni' },
      { kind: 'tool', id: 'track-aquatic', label: 'Percorso acquatico', hint: 'Canale d’acqua vero, coperto' },
      { kind: 'heading', label: 'Intorno alla pista' },
      { kind: 'tool', id: 'scenery-scenario', label: 'Scenario pronto intorno alla pista', hint: 'Otto temi, con archi e ponti sopra i binari' },
      { kind: 'tool', id: 'scenery-mouse', label: 'Posa pezzi con il mouse', hint: 'Rocce, ponti, lampioni, alberi…' }
    ]
  },
  {
    id: 'scenery',
    label: 'Scenari',
    items: [
      { kind: 'heading', label: 'Comincia da qui' },
      { kind: 'tool', id: 'scenery-scenario', label: 'Scenario pronto', hint: 'Otto temi: Maya, bosco, cristalli, Giappone…' },
      { kind: 'tool', id: 'scenery-mouse', label: 'Posa pezzi con il mouse', hint: 'Scegli un pezzo e clicca dove lo vuoi' },
      { kind: 'tool', id: 'terrarium-place', label: 'Appoggia un pezzo già fatto', hint: 'Su colline, piazze e terrari' },
      { kind: 'heading', label: 'Natura' },
      { kind: 'tool', id: 'scenery-tree', label: 'Alberi', hint: 'Tronco, rami e chioma come vuoi tu' },
      { kind: 'tool', id: 'scenery-hill', label: 'Colline e gallerie', hint: 'Anche con la galleria per il treno' },
      { kind: 'tool', id: 'scenery-cave', label: 'Grotte e tane', hint: 'Anche con il tetto che si toglie' },
      { kind: 'heading', label: 'Costruzioni' },
      { kind: 'tool', id: 'scenery-prop', label: 'Pezzi a tema', hint: 'Templi, torii, cristalli, tubi, insegne, cascate' },
      { kind: 'tool', id: 'scenery-village', label: 'Piazza completa', hint: 'Pavimento, fontana, panchine, lampioni e alberi' },
      { kind: 'tool', id: 'scenery-paving', label: 'Pavimenti e strade', hint: 'Ciottoli, lastre, curve e incroci' },
      { kind: 'tool', id: 'scenery-lamp', label: 'Lampioni', hint: 'Con la sede per il LED' },
      { kind: 'tool', id: 'scenery-bench', label: 'Panchine', hint: 'Doghe o pietra' },
      { kind: 'tool', id: 'scenery-fountain', label: 'Fontane', hint: 'Vasca vera, acqua e tubo a scelta' }
    ]
  },
  {
    id: 'castles',
    label: 'Castelli',
    items: [
      { kind: 'heading', label: 'Comincia da qui' },
      { kind: 'tool', id: 'guide-castle', label: 'Costruisci un castello passo passo', hint: 'Percorso guidato in 8 passi' },
      { kind: 'tool', id: 'castle-quick', label: 'Disegna la pianta', hint: 'Mura e torri si fanno da sole' },
      { kind: 'tool', id: 'castle-layout', label: 'Castelli pronti', hint: 'Modelli da cambiare a piacere' },
      { kind: 'heading', label: 'Pezzi' },
      { kind: 'tool', id: 'castle-structures', label: 'Mura, torri e porte', hint: 'Una alla volta, con decori e fossato' },
      { kind: 'tool', id: 'castle-bricks', label: 'Mattoni di pietra', hint: 'Il tuo mattone, con varianti realistiche' },
      { kind: 'tool', id: 'guide-brick', label: 'Disegna un mattone passo passo', hint: 'Percorso guidato in 5 passi' },
      { kind: 'heading', label: 'Intorno al castello' },
      { kind: 'tool', id: 'scenery-hill', label: 'Collina per il castello', hint: 'Cima piana e strada che sale' },
      { kind: 'tool', id: 'scenery-mouse', label: 'Posa pezzi con il mouse', hint: 'Alberi, fontane, lampioni, ponti…' }
    ]
  },
  {
    id: 'habitats',
    label: 'Terrari e formicai',
    items: [
      { kind: 'heading', label: 'Terrari' },
      { kind: 'tool', id: 'guide-terrarium', label: 'Costruisci un terrario passo passo', hint: 'Percorso guidato in 6 passi' },
      { kind: 'tool', id: 'terrarium-builder', label: 'Componi un terrario', hint: 'Pezzi uno sull’altro o affiancati' },
      { kind: 'tool', id: 'terrarium-tub', label: 'Vano con vaschetta estraibile', hint: 'Ciotola di plastica che scorre su guide' },
      { kind: 'tool', id: 'terrarium-place', label: 'Metti dentro un pezzo già fatto', hint: 'Su fondo, piani, pareti e tetto' },
      { kind: 'action', id: 'cut-list', label: 'Distinta con disegni e giunti', hint: 'Del terrario che è in scena' },
      { kind: 'heading', label: 'Un pezzo solo' },
      { kind: 'tool', id: 'terrarium-habitat', label: 'Vano terrario', hint: 'Finestre fisse, ad anta o scorrevoli' },
      { kind: 'tool', id: 'terrarium-drawers', label: 'Base con cassetti' },
      { kind: 'tool', id: 'terrarium-electronics', label: 'Vano per l’elettronica', hint: 'Schede, ventole e cavi' },
      { kind: 'tool', id: 'terrarium-lid', label: 'Coperchio', hint: 'Rete, vetro o legno' },
      { kind: 'tool', id: 'terrarium-legs', label: 'Gambe', hint: 'Per alzarlo da terra' },
      { kind: 'tool', id: 'scenery-cave', label: 'Tana liscia per animali', hint: 'Con il tetto che si toglie' },
      { kind: 'heading', label: 'Formicai' },
      { kind: 'tool', id: 'nest-modular', label: 'Formicaio a labirinto', hint: 'Camere e corridoi' },
      { kind: 'tool', id: 'nest-tower', label: 'Formicaio a torre', hint: 'Cilindrico, a ripiani' },
      { kind: 'tool', id: 'nest-outworld', label: 'Arena', hint: 'Lo spazio esterno, a pannelli' },
      { kind: 'tool', id: 'nest-tube', label: 'Portaprovetta' },
      { kind: 'tool', id: 'nest-adapter', label: 'Raccordo per tubi' },
      { kind: 'tool', id: 'nest-advanced', label: 'Formicaio · editor tecnico completo', expert: true },
      { kind: 'tool', id: 'nest-door', label: 'Cartuccia-porta universale', expert: true },
      { kind: 'tool', id: 'nest-key', label: 'Chiave doppia di giunzione', expert: true },
      { kind: 'tool', id: 'nest-vent', label: 'Griglia di ventilazione', expert: true },
      { kind: 'tool', id: 'nest-plug', label: 'Tappo circolare', expert: true }
    ]
  },
  {
    id: 'robots',
    label: 'Robot',
    items: [
      { kind: 'heading', label: 'Che robot vuoi?' },
      { kind: 'tool', id: 'robot-walker', label: 'Esapodi e camminatori', hint: '4, 6 o 8 zampe' },
      { kind: 'tool', id: 'robot-arm', label: 'Braccio robotico', hint: 'Base rotante, tre snodi e pinza' },
      { kind: 'tool', id: 'robot-turntable', label: 'Base rotante', hint: 'Disco su sfere, servo o passo-passo' },
      { kind: 'tool', id: 'robot-drone', label: 'Telaio per drone', hint: '4 o 6 motori' },
      { kind: 'heading', label: 'Fallo muovere' },
      { kind: 'tool', id: 'firmware', label: 'Programma e comandi', hint: 'Collega i motori e guidalo da terminale, Wi-Fi o pulsanti' }
    ]
  },
  {
    id: 'electronics',
    label: 'Elettronica',
    items: [
      { kind: 'heading', label: 'Luci, sensori e programma' },
      { kind: 'tool', id: 'firmware-parts', label: 'Aggiungi LED, neon, sensori e motori', hint: 'Già collegati alla scheda' },
      { kind: 'tool', id: 'firmware', label: 'Programma e simula ESP32', hint: 'Il codice accende i LED nella scena' },
      { kind: 'heading', label: 'Circuito' },
      { kind: 'tool', id: 'quick-elec', label: 'Aggiungi e collega componenti' },
      { kind: 'tool', id: 'library', label: 'Libreria dei componenti' },
      { kind: 'tool', id: 'schematic', label: 'Schema elettrico' },
      { kind: 'tool', id: 'electronics', label: 'Disposizione 2D' },
      { kind: 'tool', id: 'smart', label: 'Disponi da solo i componenti' },
      { kind: 'tool', id: 'datasheet', label: 'Datasheet PDF', expert: true },
      { kind: 'heading', label: 'Dal circuito all’oggetto' },
      { kind: 'tool', id: 'layout', label: 'Scheda PCB o millefori' },
      { kind: 'tool', id: 'assembly', label: 'Montaggio 3D dei componenti' },
      { kind: 'tool', id: 'quick-case', label: 'Scatola per il circuito', hint: 'Con le aperture per le porte' }
    ]
  },
  {
    id: 'parts',
    label: 'Pezzi e scatole',
    items: [
      { kind: 'heading', label: 'Forme semplici' },
      { kind: 'action', id: 'add-box', label: 'Blocco', hint: '5 × 5 × 3 mm' },
      { kind: 'action', id: 'add-cylinder', label: 'Cilindro', hint: 'r 2 · h 4 mm' },
      { kind: 'action', id: 'add-sphere', label: 'Sfera', hint: 'r 2 mm' },
      { kind: 'action', id: 'add-cone', label: 'Cono', hint: 'r 2 · h 4 mm' },
      { kind: 'action', id: 'add-tube', label: 'Tubo', hint: 'Ø est. 12 · int. 8 · h 30 mm' },
      { kind: 'tool', id: 'sketch', label: 'Da un disegno 2D' },
      { kind: 'action', id: 'add-parametric', label: 'Pezzo a passi modificabili', hint: 'Ogni lavorazione resta nella timeline' },
      { kind: 'heading', label: 'Scatole' },
      { kind: 'tool', id: 'quick-box', label: 'Scatola con coperchio', hint: 'Guidata' },
      { kind: 'tool', id: 'mech-box-closure', label: 'Scatole e chiusure', hint: 'Tutti i tipi di coperchio' },
      { kind: 'action', id: 'generate-enclosure', label: 'Crea la scatola del circuito', hint: 'In automatico, sulle misure dei componenti' },
      { kind: 'tool', id: 'enclosure', label: 'Misure della scatola del circuito' },
      { kind: 'heading', label: 'Meccanica' },
      { kind: 'tool', id: 'mech-gear', label: 'Ingranaggi e cremagliere' },
      { kind: 'tool', id: 'mech-motor-mount', label: 'Attacco per motore' },
      { kind: 'tool', id: 'mech-drive', label: 'Trasmissioni e attuatori' },
      { kind: 'tool', id: 'mech-iris', label: 'Diaframma a iride', hint: 'Si apre e si chiude' },
      { kind: 'tool', id: 'mech-single', label: 'Tutti i pezzi singoli', hint: 'Flange, tappi, cornici, raccordi…' },
      { kind: 'tool', id: 'mech-combined', label: 'Tutti i kit di più pezzi' },
    ]
  },
  {
    id: 'tripo',
    label: 'Tripo 3D',
    items: [
      { kind: 'heading', label: 'Crea un modello con Tripo (AI)' },
      { kind: 'tool', id: 'tripo-generate', label: 'Da una foto', hint: 'Usa i tuoi crediti Tripo' },
      { kind: 'tool', id: 'tripo-views', label: 'Da più foto', hint: 'Fronte, sinistra, retro e destra' },
      { kind: 'heading', label: 'I tuoi modelli' },
      { kind: 'tool', id: 'tripo-library', label: 'Libreria Tripo', hint: 'Modelli già generati: importa, rifai i colori' },
      { kind: 'tool', id: 'organic', label: 'Importa e lavora un modello', hint: 'File GLB: guscio, fori, griglie, snodi' },
      { kind: 'heading', label: 'Connessione' },
      { kind: 'tool', id: 'tripo-settings', label: 'Accesso e impostazioni Tripo' }
    ]
  },
  {
    id: 'edit',
    label: 'Modifica',
    items: [
      { kind: 'heading', label: 'Il pezzo selezionato' },
      { kind: 'tool', id: 'inspector', label: 'Misure, colore e posizione' },
      { kind: 'tool', id: 'timeline', label: 'Storia delle lavorazioni' },
      { kind: 'tool', id: 'mech-split', label: 'Dividi per la stampante', hint: 'Se è più grande del piatto' },
      { kind: 'tool', id: 'joints', label: 'Incastri tra due pezzi' },
      { kind: 'tool', id: 'mech-couple-boxes', label: 'Unisci due scatole' },
      { kind: 'tool', id: 'mech-fastener', label: 'Sede per magnete, vite o inserto' },
      { kind: 'tool', id: 'mech-mount-hatch', label: 'Sportellino su una piastra' },
      { kind: 'tool', id: 'mech-modifiers', label: 'Tutte le modifiche' },
      { kind: 'heading', label: 'Clicca una faccia e…' },
      { kind: 'tool', id: 'face-opening', label: 'Fai un’apertura' },
      { kind: 'tool', id: 'face-grid', label: 'Fai una griglia' },
      { kind: 'tool', id: 'face-fastener', label: 'Metti un magnete, una vite o un inserto' },
      { kind: 'tool', id: 'face-hatch', label: 'Metti uno sportello' },
      { kind: 'tool', id: 'face-sketch', label: 'Disegnaci sopra' },
      { kind: 'tool', id: 'face-couple', label: 'Attaccala a un’altra faccia' },
      { kind: 'tool', id: 'face-measure', label: 'Misura due facce', expert: true },
      { kind: 'tool', id: 'face-attach', label: 'Tutte le lavorazioni su faccia', expert: true },
      { kind: 'tool', id: 'face-rebind', label: 'Ripara riferimento faccia', expert: true },
      { kind: 'heading', label: 'Avanzate' },
      { kind: 'tool', id: 'interferences', label: 'Controllo collisioni', expert: true },
      { kind: 'tool', id: 'mechanisms', label: 'Catalogo completo', expert: true },
      { kind: 'tool', id: 'templates', label: 'Classi parametriche', expert: true },
      { kind: 'tool', id: 'assembly-classes', label: 'Classi di assemblaggio', expert: true },
      { kind: 'tool', id: 'python', label: 'Console Python', expert: true }
    ]
  },
  {
    id: 'view',
    label: 'Vista',
    items: [
      { kind: 'heading', label: 'Guarda da' },
      { kind: 'action', id: 'view-fit', label: 'Inquadra tutto', shortcut: 'F' },
      { kind: 'action', id: 'view-iso', label: 'Tre quarti' },
      { kind: 'action', id: 'view-top', label: 'Dall’alto' },
      { kind: 'action', id: 'view-front', label: 'Davanti' },
      { kind: 'action', id: 'view-right', label: 'Da destra' },
      { kind: 'heading', label: 'Mostra' },
      { kind: 'toggle', id: 'show-grid', label: 'Griglia a terra' },
      { kind: 'toggle', id: 'show-assembly', label: 'Elettronica 3D' },
      { kind: 'toggle', id: 'highlight-interferences', label: 'Pezzi che si toccano' },
      { kind: 'toggle', id: 'face-mode', label: 'Selezione faccia', shortcut: 'Esc' },
      { kind: 'heading', label: 'Finestre' },
      { kind: 'toggle', id: 'show-outliner', label: 'Elenco dei pezzi' },
      { kind: 'toggle', id: 'show-inspector', label: 'Pannello strumenti' },
      { kind: 'toggle', id: 'show-code', label: 'Codice della scena', hint: 'Python e JSON' }
    ]
  }
];

export type MenuEntry = Exclude<MenuItem, { kind: 'separator' } | { kind: 'heading' }>;
export interface MenuSection { label: string; items: MenuEntry[] }
/** The menu by headings, each one a column of the drop-down; empty ones are left out. */
export function menuSections(menu: MenuGroup, expert: boolean): MenuSection[] {
  const out: MenuSection[] = [];
  for (const it of menu.items) {
    if (it.kind === 'separator') continue;
    if (it.kind === 'heading') out.push({ label: it.label, items: [] });
    else if (expert || !it.expert) {
      if (!out.length) out.push({ label: '', items: [] });
      out[out.length - 1].items.push(it);
    }
  }
  return out.filter((s) => s.items.length);
}

/** Everyday words that are not in the names of the tools. */
const WORDS: Partial<Record<StudioToolId | StudioActionId, string>> = {
  'cut-list': 'taglio misure legno falegname tenone mortasa incastro quote stampa elenco pezzi',
  'terrarium-tub': 'ciotola bacinella vasca cassetto guide scorrevoli plastica',
  'terrarium-habitat': 'teca rettile gechi serpente plexiglass rete vetro porta sportello ciotola vaschetta',
  'terrarium-builder': 'teca rettile mobile vetrina plexiglass',
  'firmware-parts': 'luce luci striscia lampada temperatura umidità servo relè',
  firmware: 'arduino codice wifi terminale telecomando comandi led accendere',
  'scenery-scenario': 'maya bosco cristallo steampunk giapponese ghiaccio cyberpunk vulcano diorama tema',
  'scenery-prop': 'roccia rocce cascata ponte scala tempio torii pagoda lanterna fungo cristalli tubi caldaia ingranaggi insegna neon grattacielo vulcano lava ghiaccio isolotto',
  'scenery-mouse': 'metti piazza trascina roccia ponte cascata albero sposta',
  'scenery-hill': 'montagna tunnel sentiero',
  'scenery-tree': 'tronco rami chioma foglie palma abete cespuglio pianta',
  'scenery-lamp': 'luce lanterna led palo',
  'track-coaster': 'rollercoaster roller coaster giostra loop',
  'track-train': 'treno ferrovia rotaie locomotiva',
  'track-car': 'auto automobili strada',
  'track-waterslide': 'acqua biglie',
  'track-aquatic': 'acqua fiume barca pompa',
  'castle-bricks': 'muro muretto pietra',
  'castle-structures': 'muro muretto fossato ponte levatoio',
  'robot-walker': 'ragno quadrupede exapod esapode zampe',
  'robot-drone': 'quadricottero elica',
  'export-stl': 'stampare stampa 3d slicer',
  'mech-split': 'taglia troppo grande piatto',
  'quick-case': 'case contenitore custodia',
  'generate-enclosure': 'case contenitore custodia',
  'quick-box': 'contenitore astuccio',
  'nest-modular': 'formiche',
  'nest-tower': 'formiche',
  'nest-outworld': 'formiche outworld',
  organic: 'importa glb mesh modello 3d scultura statua',
  'tripo-generate': 'foto immagine tripo modello 3d ai',
  'tripo-views': 'foto immagini tripo viste',
  'tripo-library': 'tripo modelli generati',
  'tripo-settings': 'tripo chiave crediti login'
};
const plain = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[’']/g, ' ').toLowerCase();
export interface MenuHit { item: MenuEntry; menu: string }
/** Tools matching every word typed: first those with the word in the name. Expert tools are found too. */
export function searchMenus(text: string, limit = 12): MenuHit[] {
  const asked = plain(text).split(/\s+/).filter(Boolean);
  if (!asked.length) return [];
  const best = new Map<string, MenuHit & { score: number }>();
  for (const menu of STUDIO_MENUS)
    for (const item of menu.items) {
      if (item.kind === 'separator' || item.kind === 'heading') continue;
      const name = plain(item.label).split(/\s+/);
      const more = plain(`${item.hint ?? ''} ${menu.label} ${WORDS[item.id as StudioToolId] ?? ''} ${item.kind === 'tool' ? `${TOOL_META[item.id].title} ${TOOL_META[item.id].subtitle}` : ''}`).split(/\s+/);
      let score = item.expert ? -1 : 0;
      const all = asked.every((w) => {
        // «ciotole» finds «ciotola»: Italian endings change the last letter
        const stem = w.length > 4 ? w.slice(0, -1) : w;
        const inName = name.some((n) => n.startsWith(stem));
        score += inName ? 3 : 1;
        return inName || more.some((n) => n.startsWith(stem));
      });
      const key = `${item.kind}:${item.id}`, old = best.get(key);
      if (all && (!old || score > old.score)) best.set(key, { item, menu: menu.label, score });
    }
  return [...best.values()].sort((a, b) => b.score - a.score).slice(0, limit).map(({ item, menu }) => ({ item, menu }));
}

export type PrimitiveType = 'box' | 'sphere' | 'cylinder' | 'cone';

export function createPrimitiveObject(type: PrimitiveType, id: string): CadObject {
  const params: Record<string, number> =
    type === 'box'
      ? { width: 5, depth: 5, height: 3 }
      : type === 'sphere'
        ? { radius: 2 }
        : { radius: 2, height: 4 };
  const label: Record<PrimitiveType, string> = {
    box: 'Blocco',
    sphere: 'Sfera',
    cylinder: 'Cilindro',
    cone: 'Cono'
  };
  return {
    id,
    name: label[type],
    type,
    params,
    position: [0, 0, type === 'box' ? 1.5 : 2],
    rotation: [0, 0, 0],
    scale: [1, 1, 1],
    color: '#83b2d8',
    visible: true,
    cuts: []
  };
}

/** Builder tools of the "Piste & Binari" section, by family. */
export const TRACK_TOOL_BY_FAMILY: Record<'coaster' | 'train' | 'waterslide' | 'car' | 'aquatic', StudioToolId> = {
  coaster: 'track-coaster',
  train: 'track-train',
  waterslide: 'track-waterslide',
  car: 'track-car',
  aquatic: 'track-aquatic'
};

export const TRACK_TOOLS: ReadonlySet<StudioToolId> = new Set<StudioToolId>(Object.values(TRACK_TOOL_BY_FAMILY));

const TRACK_RECIPE_KINDS = new Set(['modular_track', 'track_support', 'track_vehicle', 'track_layout']);

/** Builder tools of the "Castelli" section. */
/** Step-by-step guided paths for the printable kits (workflow/guidedBuild.ts). */
export const GUIDE_TOOLS: ReadonlySet<StudioToolId> = new Set<StudioToolId>(['guide-track', 'guide-castle', 'guide-brick', 'guide-terrarium']);

/** Builder tools of the "Terrari" section: the whole stack, or one component to start from. */
export const TERRARIUM_TOOLS = {
  'terrarium-builder': null,
  'terrarium-drawers': 'drawers',
  'terrarium-habitat': 'habitat',
  'terrarium-tub': 'habitat',
  'terrarium-electronics': 'electronics',
  'terrarium-lid': 'lid',
  'terrarium-legs': 'legs'
} as const;
export type TerrariumToolId = keyof typeof TERRARIUM_TOOLS;
export const isTerrariumTool = (id: StudioToolId): id is TerrariumToolId => id in TERRARIUM_TOOLS;

/** Builder tools of the "Paesaggio" section and the element each one starts from. */
export const SCENERY_TOOLS = {
  'scenery-hill': 'hill',
  'scenery-cave': 'cave',
  'scenery-tree': 'tree',
  'scenery-village': 'village',
  'scenery-paving': 'paving',
  'scenery-bench': 'bench',
  'scenery-lamp': 'lamp',
  'scenery-fountain': 'fountain',
  'scenery-prop': 'prop'
} as const;
export type SceneryToolId = keyof typeof SCENERY_TOOLS;
export const isSceneryTool = (id: StudioToolId): id is SceneryToolId => id in SCENERY_TOOLS;

/** Builder tools of the "Robot" section. */
export const ROBOT_TOOLS = { 'robot-arm': 'arm', 'robot-turntable': 'turntable', 'robot-walker': 'walker', 'robot-drone': 'drone' } as const;
export type RobotToolId = keyof typeof ROBOT_TOOLS;
export const isRobotTool = (id: StudioToolId): id is RobotToolId => id in ROBOT_TOOLS;

/** Tripo3D (AI) tools: one workbench (TripoWorkbench) opened on the matching section. */
export const TRIPO_TAB_BY_TOOL: Partial<Record<StudioToolId, 'nuovo' | 'libreria' | 'impostazioni'>> = {
  'tripo-generate': 'nuovo',
  'tripo-views': 'nuovo',
  'tripo-library': 'libreria',
  'tripo-settings': 'impostazioni'
};

export const TRIPO_TOOLS: ReadonlySet<StudioToolId> = new Set<StudioToolId>(Object.keys(TRIPO_TAB_BY_TOOL) as StudioToolId[]);

export const CASTLE_TOOLS: ReadonlySet<StudioToolId> = new Set<StudioToolId>(['castle-quick', 'castle-bricks', 'castle-structures', 'castle-layout']);

function castleToolForRecipe(recipe: { kind?: string; preset?: unknown }): StudioToolId | null {
  if (recipe.kind === 'castle_brick') return 'castle-bricks';
  if (recipe.kind === 'castle_structure') return 'castle-structures';
  if (recipe.kind === 'castle_layout') return recipe.preset === 'quick' ? 'castle-quick' : 'castle-layout';
  return null;
}

function isCastleObject(object: CadObject): boolean {
  const kind = (object.track_recipe?.command as { kind?: string } | undefined)?.kind ?? (object.mechanical_recipe as { kind?: string } | undefined)?.kind;
  return typeof kind === 'string' && kind.startsWith('castle_');
}

function isTerrariumObject(object: CadObject): boolean {
  return (object.track_recipe?.command as { kind?: string } | undefined)?.kind === 'terrarium';
}

function isSceneryObject(object: CadObject): boolean {
  return (object.track_recipe?.command as { kind?: string } | undefined)?.kind === 'scenery';
}

function isRobotObject(object: CadObject): boolean {
  return (object.track_recipe?.command as { kind?: string } | undefined)?.kind === 'robot';
}

/**
 * Builder tool able to reopen a generated group from its recipe (formicaria and
 * tracks), or null when the group is not editable through a builder.
 */
export function builderToolForRecipe(recipe: { kind?: string; family?: unknown; preset?: unknown } | null | undefined): StudioToolId | null {
  const kind = recipe?.kind;
  if (recipe && kind?.startsWith('castle_')) return castleToolForRecipe(recipe);
  if (kind === 'terrarium') return 'terrarium-builder';
  if (kind === 'scenery') return (Object.keys(SCENERY_TOOLS) as SceneryToolId[]).find((t) => SCENERY_TOOLS[t] === (recipe as { element?: string }).element) ?? 'scenery-hill';
  if (kind === 'robot') return (Object.keys(ROBOT_TOOLS) as RobotToolId[]).find((t) => ROBOT_TOOLS[t] === (recipe as { model?: string }).model) ?? 'robot-arm';
  if (kind === 'modular_nest') return 'nest-modular';
  if (kind === 'tower_nest') return 'nest-tower';
  if (kind === 'modular_outworld') return 'nest-outworld';
  if (kind && TRACK_RECIPE_KINDS.has(kind)) {
    const fam = recipe?.family;
    return typeof fam === 'string' && fam in TRACK_TOOL_BY_FAMILY
      ? TRACK_TOOL_BY_FAMILY[fam as keyof typeof TRACK_TOOL_BY_FAMILY]
      : 'track-coaster';
  }
  return null;
}

export function validateCadPatch(
  object: CadObject | undefined,
  patch: Partial<CadObject>
): string | null {
  if (!object) return 'Oggetto non trovato.';
  if (
    object.coupling_pin &&
    ('position' in patch ||
      'rotation' in patch ||
      'scale' in patch ||
      'params' in patch ||
      'cuts' in patch)
  ) {
    return 'Perno collegato: usa Aggiorna / riallinea nella coppia.';
  }
  if (
    object.face_part_recipe &&
    ('position' in patch || 'rotation' in patch || 'scale' in patch || 'cuts' in patch)
  ) {
    return 'Parte collegata: modifica il supporto o la ricetta.';
  }
  if (isRobotObject(object) && ('scale' in patch || 'params' in patch || 'cuts' in patch)) {
    return 'Pezzo del robot: forma e misure si cambiano in Robot (Modifica…).';
  }
  if (isSceneryObject(object) && ('scale' in patch || 'params' in patch || 'cuts' in patch)) {
    return 'Pezzo del paesaggio: forma e misure si cambiano in Paesaggio (Modifica…).';
  }
  if (isTerrariumObject(object) && ('scale' in patch || 'params' in patch || 'cuts' in patch)) {
    return 'Pezzo del terrario: forma e misure si cambiano in Terrari (Modifica…).';
  }
  if (object.track_recipe && isCastleObject(object) && ('scale' in patch || 'params' in patch || 'cuts' in patch)) {
    return 'Pezzo del castello: forma e misure si cambiano nel costruttore Castelli (Modifica…).';
  }
  if (object.track_recipe && ('scale' in patch || 'params' in patch || 'cuts' in patch)) {
    return 'Pezzo pista: forma e misure si cambiano nel costruttore Piste & Binari (Modifica…).';
  }
  return null;
}

export function objectHasCoupling(obj: CadObject | undefined): boolean {
  if (!obj) return false;
  return Boolean(obj.coupling_pin || obj.timeline?.features?.some((f) => f.kind === 'face_coupling'));
}

export function removeCadObjectWithCouplings(objects: CadObject[], id: string): {
  objects: CadObject[];
  unlinkedCount: number;
} {
  const target = objects.find((o) => o.id === id);
  if (!target) return { objects, unlinkedCount: 0 };

  const cids = new Set<string>();
  if (target.coupling_pin) cids.add(target.coupling_pin);
  for (const f of target.timeline?.features ?? []) {
    const fc = f as { kind?: string; coupling_id?: string };
    if (fc.kind === 'face_coupling' && fc.coupling_id) cids.add(fc.coupling_id);
  }

  let unlinkedCount = 0;
  const filtered = objects
    .filter((o) => o.id !== id && (!o.coupling_pin || !cids.has(o.coupling_pin)))
    .map((o) => {
      let next = o.cuts.includes(id) ? { ...o, cuts: o.cuts.filter((c) => c !== id) } : o;
      if (cids.size && next.timeline?.features?.length) {
        const remaining = next.timeline.features.filter((f) => {
          const fc = f as { kind?: string; coupling_id?: string };
          const drop = fc.kind === 'face_coupling' && !!fc.coupling_id && cids.has(fc.coupling_id);
          if (drop) unlinkedCount++;
          return !drop;
        });
        if (remaining.length !== next.timeline.features.length) {
          next = { ...next, timeline: { ...next.timeline, features: remaining } };
        }
      }
      return next;
    });

  return { objects: filtered, unlinkedCount };
}

export function validateCadRemove(objects: CadObject[], id: string): string | null {
  const target = objects.find((o) => o.id === id);
  if (!target) return 'Oggetto non trovato.';
  if (target.coupling_pin || target.timeline?.features.some((f) => f.kind === 'face_coupling')) {
    return 'Rimuovi prima la coppia nel pannello Accoppia due facce.';
  }
  if (objects.some((o) => (o.id === id && o.face_part_recipe) || o.face_part_recipe?.host_id === id)) {
    return 'Rimuovi lo sportello nello strumento Lavorazioni su faccia.';
  }
  if (target.assembly_instance_id) {
    return 'Scollega prima la classe assemblaggio.';
  }
  if (objects.some((o) => o.split_recipe?.source_id === id)) {
    return 'Elimina prima le sezioni che dipendono da questo originale.';
  }
  return null;
}

export function validateCadCut(
  objects: CadObject[],
  targetId: string,
  cutterId: string
): string | null {
  const target = objects.find((o) => o.id === targetId);
  const cutter = objects.find((o) => o.id === cutterId);
  if (!target || !cutter) return 'Oggetto o utensile non trovato.';
  if (targetId === cutterId) return 'Seleziona un utensile diverso dall’oggetto.';
  if (target.type === 'line' || cutter.type === 'line') {
    return 'Le linee non possono essere usate per tagli booleani.';
  }
  if (
    [target, cutter].some(
      (o) => o.coupling_pin || o.timeline?.features.some((f) => f.kind === 'face_coupling')
    )
  ) {
    return 'Rimuovi prima la giunzione accoppiata.';
  }
  if (
    target.face_part_recipe ||
    cutter.face_part_recipe ||
    objects.some((o) => o.face_part_recipe?.host_id === target.id)
  ) {
    return 'I pezzi sportello collegati non possono essere utensili o bersagli booleani esterni.';
  }
  if (isRobotObject(target)) {
    return 'I pezzi del robot si rigenerano dalla ricetta: cambiali in Robot (Modifica…).';
  }
  if (isSceneryObject(target)) {
    return 'I pezzi del paesaggio si rigenerano dalla ricetta: cambiali in Paesaggio (Modifica…).';
  }
  if (isTerrariumObject(target)) {
    return 'I pezzi del terrario si rigenerano dalla ricetta: aggiungi i fori in Terrari (Modifica…).';
  }
  if (target.track_recipe && isCastleObject(target)) {
    return 'I pezzi del castello si rigenerano dalla ricetta: non possono ricevere tagli booleani.';
  }
  if (target.track_recipe) {
    return 'I pezzi pista si rigenerano dalla ricetta: non possono ricevere tagli booleani.';
  }
  const seen = new Set<string>();
  const reaches = (currentId: string): boolean => {
    if (currentId === targetId) return true;
    if (seen.has(currentId)) return false;
    seen.add(currentId);
    return objects.find((o) => o.id === currentId)?.cuts.some(reaches) ?? false;
  };
  if (reaches(cutterId)) return 'Taglio circolare non ammesso.';
  return null;
}

export function convertPrimitiveToParametric(
  obj: CadObject
): { object: CadObject } | { error: string } {
  if (obj.type === 'parametric' && obj.timeline) return { object: obj };
  if (obj.reference_kind || obj.generated_group || obj.assembly_instance_id || obj.template_id) {
    return {
      error:
        'Usa un corpo autonomo; per modificare un case automatico usa Impostazioni contenitore o seleziona un solido manuale.'
    };
  }
  const p = obj.params;
  let profile: Profile;
  let height: number;
  let posZ = obj.position[2];

  if (obj.type === 'box') {
    const w = Number(p.width);
    const d = Number(p.depth);
    height = Number(p.height);
    if (!Number.isFinite(w) || !Number.isFinite(d) || !Number.isFinite(height) || w <= 0 || d <= 0 || height <= 0) {
      return { error: 'Dimensioni del blocco non valide.' };
    }
    profile = { kind: 'rectangle', x: 0, y: 0, width: w, length: d };
    posZ -= height / 2;
  } else if (obj.type === 'cylinder') {
    const r = Number(p.radius);
    height = Number(p.height);
    if (!Number.isFinite(r) || !Number.isFinite(height) || r <= 0 || height <= 0) {
      return { error: 'Dimensioni del cilindro non valide.' };
    }
    profile = { kind: 'circle', x: 0, y: 0, radius: r };
    posZ -= height / 2;
  } else if (obj.type === 'extrusion') {
    const pts = p.points;
    height = Number(p.height);
    if (!Array.isArray(pts) || pts.length < 3 || !Number.isFinite(height) || height <= 0) {
      return { error: 'Profilo o altezza dell’estrusione non validi.' };
    }
    profile = { kind: 'polygon', points: pts.map((pt) => [pt[0], pt[1]] as Point) };
  } else {
    return {
      error:
        'I modificatori parametrici supportano blocchi, cilindri, estrusioni e corpi parametrici. Per sfere o coni usa "+ Foro booleano".'
    };
  }

  const timeline: BodyTimeline = { profile, height, features: [] };
  return {
    object: {
      ...obj,
      type: 'parametric',
      params: {},
      position: [obj.position[0], obj.position[1], posZ],
      timeline
    }
  };
}

function round2(n: number): number {
  return Number(n.toFixed(2));
}

function timelineProfileExtent(tl: BodyTimeline): { cx: number; cy: number; w: number; l: number } {
  const p = tl.profile;
  if (p.kind === 'rectangle') {
    return { cx: p.x, cy: p.y, w: p.width, l: p.length };
  }
  if (p.kind === 'circle') {
    return { cx: p.x, cy: p.y, w: p.radius * 2, l: p.radius * 2 };
  }
  if (p.kind === 'polygon' && p.points.length >= 2) {
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const [x, y] of p.points) {
      if (x < minX) minX = x;
      if (x > maxX) maxX = x;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }
    return { cx: (minX + maxX) / 2, cy: (minY + maxY) / 2, w: maxX - minX, l: maxY - minY };
  }
  if (p.kind === 'mixed' && p.entities.length > 0) {
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const e of p.entities) {
      if (e.kind === 'segment') {
        minX = Math.min(minX, e.start[0], e.end[0]);
        maxX = Math.max(maxX, e.start[0], e.end[0]);
        minY = Math.min(minY, e.start[1], e.end[1]);
        maxY = Math.max(maxY, e.start[1], e.end[1]);
      } else {
        minX = Math.min(minX, e.center[0] - e.radius);
        maxX = Math.max(maxX, e.center[0] + e.radius);
        minY = Math.min(minY, e.center[1] - e.radius);
        maxY = Math.max(maxY, e.center[1] + e.radius);
      }
    }
    if (Number.isFinite(minX)) {
      return { cx: (minX + maxX) / 2, cy: (minY + maxY) / 2, w: maxX - minX, l: maxY - minY };
    }
  }
  return { cx: 0, cy: 0, w: 10, l: 10 };
}

function adaptFeatureToTimeline(f: ReturnType<typeof feature>, tl: BodyTimeline): ReturnType<typeof feature> {
  const { cx, cy, w, l } = timelineProfileExtent(tl);
  const h = tl.height;
  const minXY = Math.min(w, l);
  const minDim = Math.min(minXY, h);

  const hasTopShell = tl.features.some(
    (ft) => ft.enabled !== false && ft.kind === 'shell' && ft.opening === '+Z'
  );
  switch (f.kind) {
    case 'fillet':
      return { ...f, radius: Math.min(f.radius, Math.max(0.1, round2(minDim * 0.2))) };
    case 'chamfer':
      return { ...f, distance: Math.min(f.distance, Math.max(0.1, round2(minDim * 0.15))) };
    case 'shell':
      return { ...f, thickness: Math.min(f.thickness, Math.max(0.2, round2(minDim * 0.2))) };
    case 'hole':
      return {
        ...f,
        x: round2(cx),
        y: round2(cy),
        through: hasTopShell ? true : f.through,
        diameter: Math.min(f.diameter, Math.max(0.4, round2(minXY * 0.45))),
        depth: Math.min(f.depth, Math.max(0.3, round2(h * 0.5)))
      };
    case 'pocket':
      return {
        ...f,
        x: round2(cx),
        y: round2(cy),
        through: hasTopShell ? true : f.through,
        width: Math.min(f.width, Math.max(0.5, round2(w * 0.5))),
        length: Math.min(f.length, Math.max(0.5, round2(l * 0.5))),
        depth: Math.min(f.depth, Math.max(0.2, round2(h * 0.4)))
      };
    case 'boss':
      return {
        ...f,
        x: round2(cx),
        y: round2(cy),
        diameter: Math.min(f.diameter, Math.max(0.6, round2(minXY * 0.5))),
        height: Math.min(f.height, Math.max(0.5, round2(h * 0.8)))
      };
    case 'box_cut':
      return {
        ...f,
        x: round2(cx),
        y: round2(cy),
        width: Math.min(f.width, Math.max(0.5, round2(w * 0.5))),
        length: Math.min(f.length, Math.max(0.5, round2(l * 0.5))),
        height: Math.min(f.height, Math.max(0.4, round2(h * 0.6)))
      };
    case 'box_add':
      return {
        ...f,
        x: round2(cx),
        y: round2(cy),
        z: round2(h),
        width: Math.min(f.width, Math.max(0.5, round2(w * 0.6))),
        length: Math.min(f.length, Math.max(0.5, round2(l * 0.6))),
        height: Math.min(f.height, Math.max(0.4, round2(h * 0.6)))
      };
    case 'shaft_bore': {
      const diam = Math.min(f.diameter, Math.max(0.6, round2(minXY * 0.45)));
      return {
        ...f,
        x: round2(cx),
        y: round2(cy),
        diameter: diam,
        flat_depth: Math.min(f.flat_depth, Math.max(0.1, round2(diam * 0.2)))
      };
    }
    default:
      return f;
  }
}

export function appendModifierToCadObject(
  obj: CadObject,
  kind: ModifierKind
): { object: CadObject; featureId: string } | { error: string } {
  const conv = convertPrimitiveToParametric(obj);
  if ('error' in conv) return conv;
  const tl = conv.object.timeline!;
  if (tl.features.length >= 80) {
    return { error: 'Limite massimo di 80 lavorazioni raggiunto.' };
  }
  const f = adaptFeatureToTimeline(feature(kind), tl);
  return {
    object: {
      ...conv.object,
      timeline: {
        ...tl,
        features: [...tl.features, f]
      }
    },
    featureId: f.id
  };
}

export function createBooleanHoleForObject(target: CadObject, holeId: string): CadObject {
  const h =
    target.type === 'parametric' && target.timeline
      ? Math.max(target.timeline.height * 2, 12)
      : Math.max(Number(target.params.height ?? target.params.radius ?? 4) * 2.5, 12);
  const zCenter =
    target.type === 'parametric' && target.timeline
      ? target.position[2] + target.timeline.height / 2
      : target.position[2];
  return {
    id: holeId,
    name: `Foro su ${target.name}`,
    type: 'cylinder',
    params: { radius: 2, height: h },
    position: [target.position[0], target.position[1], zCenter],
    rotation: [0, 0, 0],
    scale: [1, 1, 1],
    color: '#d88383',
    visible: false,
    cuts: []
  };
}

export function removeElectronicInstance(project: Project, instanceId: string): Project {
  const instances = project.instances.filter((i) => i.id !== instanceId);
  const nets = project.nets
    .map((n) => ({
      ...n,
      endpoints: n.endpoints.filter((e) => e.instance_id !== instanceId)
    }))
    .filter((n) => n.endpoints.length > 1);
  let package_poses = project.package_poses;
  if (package_poses && instanceId in package_poses) {
    package_poses = { ...package_poses };
    delete package_poses[instanceId];
  }
  let firmware = project.firmware;
  if (firmware && (instanceId in firmware.devices || firmware.board === instanceId)) {
    const devices = { ...firmware.devices };
    delete devices[instanceId];
    firmware = { ...firmware, devices, board: firmware.board === instanceId ? null : firmware.board };
  }
  return { ...project, instances, nets, ...(project.package_poses ? { package_poses } : {}), ...(project.firmware ? { firmware } : {}) };
}

export function duplicateCadObject(obj: CadObject, newId: string, offsetX = 10): CadObject {
  const clone: CadObject = JSON.parse(JSON.stringify(obj));
  clone.id = newId;
  clone.name = `${obj.name} (copia)`;
  clone.position = [obj.position[0] + offsetX, obj.position[1], obj.position[2]];
  clone.cuts = [];
  if (clone.timeline?.features?.length) {
    clone.timeline.features = clone.timeline.features.filter((f) => f.kind !== 'face_coupling');
  }
  delete clone.generated_group;
  delete clone.generated_role;
  delete clone.coupling_pin;
  delete clone.face_part_recipe;
  delete clone.assembly_instance_id;
  delete clone.template_id;
  delete clone.split_recipe;
  return clone;
}

export function repairDuplicateCouplings(objects: CadObject[]): {
  objects: CadObject[];
  repairedCount: number;
} {
  const seenRoles = new Map<string, Map<string, string>>();
  const keepFeature = new Set<string>();
  const occurrences: { objIdx: number; featIdx: number; cid: string; role: string; key: string }[] = [];

  for (let i = 0; i < objects.length; i++) {
    const feats = objects[i].timeline?.features;
    if (!feats?.length) continue;
    for (let j = 0; j < feats.length; j++) {
      const f = feats[j] as { kind?: string; coupling_id?: string; role?: string };
      if (f.kind !== 'face_coupling' || !f.coupling_id || (f.role !== 'a' && f.role !== 'b')) continue;
      const key = `${i}:${j}`;
      occurrences.push({ objIdx: i, featIdx: j, cid: f.coupling_id, role: f.role, key });
      let roles = seenRoles.get(f.coupling_id);
      if (!roles) {
        roles = new Map();
        seenRoles.set(f.coupling_id, roles);
      }
      if (!roles.has(f.role)) {
        roles.set(f.role, key);
      }
    }
  }

  for (const [, roles] of seenRoles) {
    const aKey = roles.get('a');
    const bKey = roles.get('b');
    if (aKey && bKey) {
      keepFeature.add(aKey);
      keepFeature.add(bKey);
    }
  }

  const removeByObj = new Map<number, Set<number>>();
  let repairedCount = 0;
  for (const occ of occurrences) {
    if (!keepFeature.has(occ.key)) {
      let set = removeByObj.get(occ.objIdx);
      if (!set) {
        set = new Set();
        removeByObj.set(occ.objIdx, set);
      }
      set.add(occ.featIdx);
      repairedCount++;
    }
  }

  if (repairedCount === 0) return { objects, repairedCount: 0 };

  const validCids = new Set<string>();
  for (const [cid, roles] of seenRoles) {
    if (roles.has('a') && roles.has('b')) validCids.add(cid);
  }

  const next = objects
    .filter((o) => !o.coupling_pin || validCids.has(o.coupling_pin))
    .map((o) => o);

  const nextFinal = next.map((o) => {
    const origIdx = objects.indexOf(o);
    const bad = removeByObj.get(origIdx);
    if (!bad || !o.timeline?.features) return o;
    return {
      ...o,
      timeline: {
        ...o.timeline,
        features: o.timeline.features.filter((_, idx) => !bad.has(idx))
      }
    };
  });

  return { objects: nextFinal, repairedCount };
}

export function preparePartsForScene(
  existing: CadObject[],
  parts: CadObject[],
  makeId: () => string
): { objects: CadObject[]; addedIds: string[] } | { error: string } {
  if (!parts.length) return { error: 'Nessun pezzo da aggiungere.' };
  if (existing.length + parts.length > MAX_SCENE_OBJECTS) {
    return { error: SCENE_FULL };
  }
  const idMap = new Map<string, string>();
  const groupMap = new Map<string, string>();
  for (const p of parts) {
    idMap.set(p.id, makeId());
    if (p.mechanical_group && !groupMap.has(p.mechanical_group)) {
      groupMap.set(p.mechanical_group, makeId());
    }
  }
  // If multiple parts were inserted together without a mechanical_group, assign one shared group ID.
  const fallbackGroupId = parts.length > 1 ? makeId() : '';
  const addedIds: string[] = [];
  const cloned = parts.map((p) => {
    const copy: CadObject = JSON.parse(JSON.stringify(p));
    const nextId = idMap.get(p.id)!;
    copy.id = nextId;
    copy.cuts = (copy.cuts ?? [])
      .map((cid) => idMap.get(cid))
      .filter((cid): cid is string => Boolean(cid));
    if (p.mechanical_group) {
      copy.mechanical_group = groupMap.get(p.mechanical_group)!;
    } else if (fallbackGroupId) {
      copy.mechanical_group = fallbackGroupId;
    }
    if (!copy.assembly_pose) {
      copy.assembly_pose = {
        position: [...copy.position],
        rotation: [...copy.rotation]
      };
    }
    delete copy.generated_group;
    delete copy.generated_role;
    addedIds.push(nextId);
    return copy;
  });
  return { objects: [...existing, ...cloned], addedIds };
}

export function appendHolePresetToCadObject(
  obj: CadObject,
  diameter: number
): { object: CadObject; featureId: string } | { error: string } {
  if (!Number.isFinite(diameter) || diameter <= 0) {
    return { error: 'Diametro foro non valido.' };
  }
  const res = appendModifierToCadObject(obj, 'hole');
  if ('error' in res) return res;
  const tl = res.object.timeline!;
  const updatedFeatures = tl.features.map((f) =>
    f.id === res.featureId && f.kind === 'hole'
      ? { ...f, diameter, through: true, label: `Foro Ø ${diameter} mm` }
      : f
  );
  return {
    object: {
      ...res.object,
      timeline: { ...tl, features: updatedFeatures }
    },
    featureId: res.featureId
  };
}

export function nextTransparencyOpacity(current?: number): number {
  return (current ?? 1) < 0.99 ? 1 : 0.25;
}
