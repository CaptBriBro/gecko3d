from typing import Protocol
from ..core.errors import InvalidInput
from ..domain.models import Project
from .catalog import ComponentCatalog


class ProjectStore(Protocol):
    def all(self) -> list[Project]: ...
    def get(self, project_id: str) -> Project: ...
    def create(self, project: Project) -> Project: ...
    def save(self, project: Project) -> Project: ...


class ProjectService:
    def __init__(self, repository: ProjectStore, catalog: ComponentCatalog):
        self.repository = repository
        self.catalog = catalog

    def list(self) -> list[Project]:
        return self.repository.all()

    def get(self, project_id: str) -> Project:
        return self.repository.get(project_id)

    def create(self, project: Project) -> Project:
        if project.revision != 0:
            raise InvalidInput('A new project must start at revision 0')
        return self.repository.create(project)

    def demo(self) -> Project:
        return self.create(self.catalog.demo())

    def save(self, project_id: str, project: Project) -> Project:
        if project_id != project.id:
            raise InvalidInput('Project ID mismatch')
        return self.repository.save(project)
