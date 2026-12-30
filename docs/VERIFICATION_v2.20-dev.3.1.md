# Verifica mirata dev.3.1 — 7 dicembre 2026

Base: archivio utente forma-maker-studio-v2.20-dev.3(2).zip, 2411 file, integrità ZIP verificata, versione interna 2.20.0-dev.3. La copia contiene già 77 test mirati riportati dal precedente sviluppo. Il modulo indipendente dev.3.1 è stato consultato e la strategia integrata nel servizio esistente, non installato come secondo motore.

- 83 test superati in 13,40 s: 6 nuovi + 77 regressioni mirate; include approvazione esplicita, token obsoleto, opzioni mutate, tagli su striscia già cablata, limiti, conflitto fisso, approvazione parziale. SQLModel non disponibile: shim esterno Pydantic BaseModel per test isolati. Nessun test DB reale.
- Demo generata dal backend: 8 reti connesse, 16 pin, 2 fili preesistenti e 1 taglio preesistente conservati; 5 fili e 1 taglio nuovi; approvazione identica al ricalcolo. PNG derivato dal report. Render inizialmente fallito per PYTHONPATH mancante; rieseguito correttamente con il backend nel percorso.
- TypeScript mirato `tsc -p frontend/tests/tsconfig.dev22.json`: exit 0. Build Vite: exit 127, eseguibile mancante. Svelte, HTTP end-to-end e browser non verificati.
- Limiti: grafo nominale, strategia greedy non ottima, nessuna saldatura reale, accessibilità, sicurezza elettrica, 3D, persistenza delle ricette o integrazione del PCB nel nuovo grafo. Token non è firma o autorizzazione. La verifica riguarda lo snapshot inviato, non concorrenza DB.
- Nessuna regressione integrale o collaudo fisico. Conservare tutti i residui storici.

Consegna: 2431 file, tutti i 2411 percorsi precedenti conservati, 20 nuovi.
