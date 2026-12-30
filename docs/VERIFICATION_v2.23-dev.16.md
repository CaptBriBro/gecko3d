# Verifiche — v2.23-dev.16

| Controllo | Esito |
|---|---|
| mimir `pytest modelli_3d/tests mcp_remoto/tests tripo3d/tests connettori/tests` | 210 passati |
| Forma `pytest tests/test_tripo_progetto.py tests/test_organic_placement.py tests/test_organic_tripo.py` | 21 passati |
| Forma suite backend completa | 1619 passati, 57 falliti, tutti preesistenti: 31 `closures.py:75` (dimensions a 5 valori), 8 `lxml` mancante, impronte di esempi legacy, schema `action-schema.json` non rigenerato (Track/Nest/Fastener), `pytest.approx` annidato, messaggi interferenza |
| `npm run check` | 0 errori nei file toccati (5 errori preesistenti in FeatureEditor, MechanicalWizard, CAD) |
| `npm run test:workflow` | 211 passati (incluso `tripoViews.test.cjs`) |
| `npm run build` | riuscita |
| `scripts/check-local.py` | moduli mimir e `mcp` trovati, `ready_for_verification: true` |
| Doppioni: `grep "def inspect_glb\|class TripoMCP\|LoopbackCallback\|def unpack\|def local_matrix"` in backend | nessuna definizione |

## Da provare a mano (richiede account Tripo e crediti)
1. Collega account → riavvia Forma → resta collegato.
2. 3 viste → Prepara → Approva → avanzamento → Importa a 120 mm.
3. Studio3D: ＋ alla scena, sposta e ruota, annulla.
4. Organic: guscio 2,5 mm, vano scheda, canale → ⤓ usa versione scavata.
5. "I miei modelli Tripo" mostra i modelli fatti su Tripo Studio.
6. `python -m tripo3d.cli --ricorda` funziona.

## Compatibilità impronte
`organic_placements` è escluso dall'impronta del piano spaziale (riferimento visivo) e tolto dall'impronta di storia quando vuoto, come gli altri campi aggiunti: i progetti esistenti non diventano obsoleti.
