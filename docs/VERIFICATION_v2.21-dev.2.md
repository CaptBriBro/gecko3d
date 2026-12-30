# Revisione e verifiche — v2.21.0-dev.2

Base v2.21-dev.1, 2557 file. Revisione mirata archivio GLB, contratto MCP preesistente, route organic, client, modelli frontend, Svelte. Scelta progettuale: conservare buffer originali e attribuire indici separati per non alterare UV/PBR; niente dipendenze CGAL o IA aggiuntive, metodi geometrici NumPy/SciPy. Non audit integrale.

- 195 test mirati passati (18 nuovi + 177 regressioni). Nuovi test: tre metodi, determinismo, conservazione esatta dei triangoli, UV e BIN; salvataggio PBR; seam, nodi istanziati, isole, non-manifold, degeneri, indici fuori range, scene malformate e formati incompatibili; API segment/parts/isolate, scala/genitore, immutabilità. Suite precedente con shim SQLModel=Pydantic BaseModel esterno (SQLModel assente), CadQuery/NumPy/SciPy reali. Nessun database reale o regressione integrale.
- Demo originale e 4 derivati (connected, crease, geodesic, parte isolata). Trimesh reimport: 5640 triangoli per ciascuna segmentazione, 1927 per singola parte, tutte le mesh visual.kind texture; geodesic 5 parti. Render CPU della baseColor UV, non browser/PBR completo. Nessun STL/STEP nuovo.
- TypeScript mirato modelli/API exit 0. Vite mancante (exit 127), Svelte/WebGL non collaudati. MCP SDK e account non disponibili; nessuna operazione live, nessun credito. Il percorso remoto è quello autorizzato CLI dev.1; la GUI non invia richieste MCP direttamente.
- Limiti: GLB standard statico non compresso, una scena completa; segmentazione per primitiva, exact-weld solo grafo, non semantica; indici e buffer condivisi, non mesh ricostruite; cap/repair, taglio manuale e verifica topologica completa non implementati. PBR preservato per riferimento, non validazione di tutti i campi o verifica resa del renderer. Non garantisce superfici chiuse, sicurezza o stampabilità.

Consegna: 2577 file; tutti i 2557 percorsi precedenti conservati; 20 nuovi percorsi.
