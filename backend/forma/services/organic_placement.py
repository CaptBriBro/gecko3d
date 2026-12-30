"""GLB of the organic archive placed in the 3D scene (Project.organic_placements).

Placement is visual reference geometry: it never enters B-rep/STEP exports or CAD interference.
Switching to a dug-out version is always explicit and only toward a descendant of the current asset.
"""
from uuid import uuid4
from ..domain.models import OrganicPlacement, Project
from .organic_assets import OrganicArchive


class OrganicPlacementService:
    def __init__(self, archive: OrganicArchive):
        self.archive = archive

    def create(self, project: Project, asset_id: str, location=(0, 0, 0)) -> OrganicPlacement:
        ref = self.archive.get(project.id, asset_id)
        if len(project.organic_placements) >= 32: raise ValueError('Massimo 32 modelli 3D in scena')
        return OrganicPlacement(id=uuid4().hex, asset_id=ref.id, name=ref.name, location=tuple(location))

    def descendants(self, project_id: str, asset_id: str) -> list:
        """Derived versions (shell, cavities, channels...) of ``asset_id``, newest last."""
        assets = self.archive.list(project_id); children = {}
        for a in assets: children.setdefault(a.parent_id, []).append(a)
        out, todo = [], list(children.get(asset_id, []))
        while todo:
            a = todo.pop(0); out.append(a); todo.extend(children.get(a.id, []))
        return out

    def switch(self, project: Project, placement_id: str, asset_id: str) -> OrganicPlacement:
        placement = next((p for p in project.organic_placements if p.id == placement_id), None)
        if placement is None: raise ValueError('Modello 3D non presente nella scena')
        if asset_id not in {a.id for a in self.descendants(project.id, placement.asset_id)}:
            raise ValueError('Si può passare solo a una versione derivata (scavata) di questo modello')
        ref = self.archive.get(project.id, asset_id)
        return placement.model_copy(update={'asset_id': ref.id, 'name': ref.name})
