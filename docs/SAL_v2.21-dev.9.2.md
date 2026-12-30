# SAL — v2.21-dev.9.2

- Implementato: ricerca automatica assiale dei drenaggi TPMS con direzioni, diametro e numero porte configurabili, riutilizzo verifiche del motore manuale, continuità discreta e protezione cavità chiuse e keepout, rifiuto predefinito delle sacche residue. Ricerca limitata, non ottimo globale; texture attive non trasferite sul derivato.
- Implementato: analisi non distruttiva di spessore mediante apertura a sfera discreta, strati voxel non supportati dal precedente entro distanza parametrica, cavità chiuse, mappe di sezione e confronto angolare sei orientamenti. Non è misura continua, FEA o slicer.
- Integrati: API di analisi, estensione ricetta TPMS, tipi e client TypeScript, pannello Svelte con mappa e JSON, modalità automatica nel pannello reticoli.
- Demo: stesso Gyroid sigillato e drenato automaticamente; 3 regioni vuote iniziali, 2 porte Ø6 mm in 2 tentativi, 100% nuovi voxel vuoti collegati all'esterno, zero intrappolati. Dieci geometrie reimportate (4 GLB, 4 STL, 2 3MF). Test dedicati 14 nuovi più 14 dev.9.1 superati. Nessun credito remoto.
- Residui: routing libero e target drenato, strozzature e spessori continui, rinforzi automatici, trasferimento texture, supporti effettivi e slicer, prove fisiche, backlog meccanico e fluidico. Prossimo incremento dev.9.3 per consolidare ottimizzazione locale e preparazione alla produzione, poi v2.22 Unified AI Designer.

Verifica definitiva: 584 test mirati superati (570 precedenti + 14 nuovi), controllo TypeScript mirato riuscito, Vite non disponibile. Vedi VERIFICATION_v2.21-dev.9.2.md e relativi log.
