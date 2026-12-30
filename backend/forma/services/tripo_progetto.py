"""Forma adapter for mimir ``tripo3d``: wires session, settings and journal to the Forma data folder and
imports the generated GLB into the project's organic archive with a real millimetre scale.

All Tripo logic (MCP, OAuth, approvals, transfers, GLB validation) lives in mimir; nothing is duplicated here.
"""
from pathlib import Path
from modelli_3d import mm_per_unita
from mcp_remoto import GestoreSessione, RegistroSuFile, TokenSuFile
from tripo3d import SERVER_TRIPO, ArchivioImpostazioniFile, FlussoTripo
from .organic_assets import OrganicArchive


class TripoProgetto:
    def __init__(self, data_root, organic_root, *, gestore=None, flusso=None):
        root = Path(data_root)
        self.impostazioni = ArchivioImpostazioniFile(root / 'tripo-settings.json')
        self.registro = RegistroSuFile(root / 'tripo-journal')
        self.gestore = gestore or GestoreSessione(SERVER_TRIPO, TokenSuFile(root / 'tripo-auth' / 'oauth.json'))
        self.flusso = flusso or FlussoTripo(self.gestore.richiedi_cliente, self.registro, self.impostazioni)
        self.organic_root = Path(organic_root)

    def imported_refs(self, project_id: str) -> list[str]:
        return [a.tripo_ref for a in OrganicArchive(self.organic_root).list(project_id) if a.tripo_ref]

    async def importa(self, project_id: str, piano_id: str, *, lato_mm: float, nome: str | None = None, confermato=False):
        if not isinstance(lato_mm, (int, float)) or not 0.1 <= lato_mm <= 10_000: raise ValueError('Dimensione reale non valida: tra 0,1 e 10000 mm')
        esito = await self.flusso.esegui_import(piano_id, confermato=confermato)
        scala = mm_per_unita(esito['ingombro'], lato_mm)
        name = (nome or esito['nome'] or 'Modello Tripo').strip()[:160] or 'Modello Tripo'
        ref = OrganicArchive(self.organic_root).add(project_id, esito['dati'], name=name, mm_per_unit=scala, source='tripo',
                                                    stage='original', tripo_ref=esito['tripo_ref'])
        self.impostazioni.aggiorna(lato_reale_mm_predefinito=float(lato_mm))
        return ref
