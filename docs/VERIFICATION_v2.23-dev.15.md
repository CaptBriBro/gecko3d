# Verifiche dev.15

| Verifica | Esito |
|---|---|
| npm run test:workflow | 134 passati |
| test_bundle_spatial.py | 8 passati |
| test_project_bundle.py, test_bundle_dependencies.py, test_restore_journal.py, test_portable_project.py, test_spatial_dependencies.py, test_local_launch.py | 67 passati |
| tsc -p tests/tsconfig.dev22.json | nessuna diagnostica |
| Demo spaziale | exit 0, 4 STEP e 4 STL reimportati |
| check-local.py | exit 1, SQLModel e dipendenze frontend assenti |
| npm run build | exit 127, Vite non trovato |

Il backend mirato usa un modulo SQLModel sostitutivo esterno all'archivio per consentire gli import (BaseModel Pydantic), non una verifica del repository reale. I checkpoint e SQLite della demo sono reali. I test unitari del ripristino usano anche un repository in memoria. Non sono stati verificati browser, interfaccia Svelte compilata, regressione globale, utenti non esperti, Windows/macOS, hardware o deploy. Le nuove impronte spaziali sono ricalcolate solo dopo la verifica della sorgente, non provano autenticità dei dati né validità fisica. I vecchi piani obsoleti devono essere rigenerati prima dell'export. Le ricette ibride restano bloccate.
