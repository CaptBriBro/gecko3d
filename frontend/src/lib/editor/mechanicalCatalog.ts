export type MechanicalKind =
  | 'gasket_flange'
  | 'port_plug'
  | 'retaining_frame'
  | 'vent_grille'
  | 'test_tube_holder'
  | 'sensor_bezel'
  | 'modular_outworld'
  | 'tube_adapter'
  | 'door_cartridge'
  | 'joint_key'
  | 'nest_connector'
  | 'tower_nest'
  | 'modular_nest'
  | 'drive'
  | 'gear'
  | 'motor_mount'
  | 'iris'
  | 'split'
  | 'box_closure'
  | 'sliding_hatch'
  | 'mount_hatch'
  | 'box_portal'
  | 'couple_boxes'
  | 'fastener';

export type MechanicalCategory = 'single' | 'combined' | 'modifier';

export interface MechanicalCategoryMeta {
  id: MechanicalCategory;
  label: string;
  shortLabel: string;
  description: string;
  badge: string;
}

export interface MechanicalCatalogItem {
  kind: MechanicalKind;
  category: MechanicalCategory;
  label: string;
  hint: string;
  legacy?: boolean;
}

export const MECHANICAL_CATEGORIES: MechanicalCategoryMeta[] = [
  {
    id: 'single',
    label: 'Oggetti singoli',
    shortLabel: 'Singoli',
    description: 'Crea un nuovo pezzo indipendente da aggiungere alla scena.',
    badge: 'Nuovo pezzo'
  },
  {
    id: 'combined',
    label: 'Oggetti combinati',
    shortLabel: 'Combinati',
    description: 'Crea un kit multi-pezzo coordinato (meccanismi, contenitori e formicai).',
    badge: 'Multi-pezzo'
  },
  {
    id: 'modifier',
    label: 'Modificatori',
    shortLabel: 'Modificatori',
    description: 'Applica una lavorazione, un taglio o un accoppiamento a oggetti già in scena.',
    badge: 'Su esistenti'
  }
];

export const MECHANICAL_ITEMS: MechanicalCatalogItem[] = [
  // === Oggetti singoli ===
  { kind: 'gear', category: 'single', label: 'Ingranaggio / cremagliera', hint: 'Ruota dentata, coppia o cremagliera' },
  { kind: 'motor_mount', category: 'single', label: 'Flangia motore', hint: 'Piastra forata per stepper, servo o lineare' },
  { kind: 'gasket_flange', category: 'single', label: 'Flangia e guarnizione', hint: 'Flangia con gola di tenuta' },
  { kind: 'port_plug', category: 'single', label: 'Tappo circolare', hint: 'Chiusura per fori e porte tubo' },
  { kind: 'retaining_frame', category: 'single', label: 'Cornice ritenzione', hint: 'Cornice forata per pannelli o reti' },
  { kind: 'vent_grille', category: 'single', label: 'Griglia ventilazione', hint: 'Feritoie con sede per rete' },
  { kind: 'test_tube_holder', category: 'single', label: 'Portaprovetta', hint: 'Supporto con flangia e uscita tubo' },
  { kind: 'sensor_bezel', category: 'single', label: 'Cornice display / sensore', hint: 'Mascherina con battuta per modulo' },
  { kind: 'tube_adapter', category: 'single', label: 'Raccordo passante XYZ', hint: 'Adattatore rigido tra due diametri' },
  { kind: 'joint_key', category: 'single', label: 'Chiave doppia universale', hint: 'Chiave di giunzione a coda di rondine' },
  { kind: 'nest_connector', category: 'single', label: 'Chiave doppia (compatibilità)', hint: 'Versione legacy per formicai', legacy: true },

  // === Oggetti combinati (inclusi formicai) ===
  { kind: 'iris', category: 'combined', label: 'Iride (kit meccanico)', hint: 'Anelli, lamelle, perni e azionamento' },
  { kind: 'drive', category: 'combined', label: 'Trasmissioni e attuatori', hint: 'Planetario, cinghia, vite, cuscinetto…' },
  { kind: 'box_closure', category: 'combined', label: 'Scatola e chiusure parametriche', hint: 'Corpo e coperchio con snap, cerniera, flangia…' },
  { kind: 'sliding_hatch', category: 'combined', label: 'Sportellino con guide', hint: 'Telaio e pannello scorrevole autonomo' },
  { kind: 'box_portal', category: 'combined', label: 'Portale tra due scatole nuove', hint: 'Coppia di scatole collegate con passaggio' },
  { kind: 'door_cartridge', category: 'combined', label: 'Cartuccia-porta universale', hint: 'Telaio, inserto scorrevole e perno' },
  { kind: 'modular_nest', category: 'combined', label: 'Formicaio modulare (labirinto)', hint: 'Camere, labirinto, griglia e pareti curve' },
  { kind: 'tower_nest', category: 'combined', label: 'Formicaio verticale cilindrico', hint: 'Torre a ripiani con passaggi sfalsati' },
  { kind: 'modular_outworld', category: 'combined', label: 'Arena / Outworld a pannelli', hint: 'Contenitore modulare con porte e sportello' },

  // === Modificatori su oggetti esistenti ===
  { kind: 'split', category: 'modifier', label: 'Sezionamento per stampante', hint: 'Divide un solido esistente con perni' },
  { kind: 'fastener', category: 'modifier', label: 'Sede magnete / vite / inserto', hint: 'Aggiunge una sede su un corpo esistente' },
  { kind: 'mount_hatch', category: 'modifier', label: 'Sportellino su piastra esistente', hint: 'Applica una porta scorrevole su un pezzo' },
  { kind: 'couple_boxes', category: 'modifier', label: 'Unisci due scatole esistenti', hint: 'Crea un passaggio tra due box in scena' }
];

export function getMechanicalItem(kind: MechanicalKind): MechanicalCatalogItem {
  return MECHANICAL_ITEMS.find((it) => it.kind === kind) ?? MECHANICAL_ITEMS[0];
}

export function getMechanicalCategory(kind: MechanicalKind): MechanicalCategory {
  return getMechanicalItem(kind).category;
}

export function getMechanicalCategoryMeta(category: MechanicalCategory): MechanicalCategoryMeta {
  return MECHANICAL_CATEGORIES.find((c) => c.id === category) ?? MECHANICAL_CATEGORIES[0];
}

export function getItemsByCategory(category: MechanicalCategory): MechanicalCatalogItem[] {
  return MECHANICAL_ITEMS.filter((it) => it.category === category);
}

export function getDefaultKindForCategory(category: MechanicalCategory): MechanicalKind {
  if (category === 'combined') return 'iris';
  if (category === 'modifier') return 'split';
  return 'gear';
}
