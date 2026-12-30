"""Persistence adapter: no FastAPI imports, atomic optimistic locking."""
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine, select
from ..core.errors import Conflict, NotFound
from ..domain.models import Project
from .tables import ProjectRow


class ProjectRepository:
    def __init__(self, url: str):
        options = {'connect_args': {'check_same_thread': False}} if url.startswith('sqlite') else {}
        if url in ('sqlite://', 'sqlite:///:memory:'):
            options['poolclass'] = StaticPool
        self.engine = create_engine(url, **options)
        SQLModel.metadata.create_all(self.engine)

    def all(self) -> list[Project]:
        with Session(self.engine) as session:
            rows = session.exec(select(ProjectRow).order_by(ProjectRow.id)).all()
            return [Project.model_validate_json(row.payload) for row in rows]

    def get(self, project_id: str) -> Project:
        with Session(self.engine) as session:
            row = session.get(ProjectRow, project_id)
            if row is None:
                raise NotFound('Project not found')
            return Project.model_validate_json(row.payload)

    def create(self, project: Project) -> Project:
        with Session(self.engine) as session:
            session.add(ProjectRow(id=project.id, revision=project.revision,
                                   payload=project.model_dump_json()))
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise Conflict('Project already exists') from exc
        return project

    def save(self, project: Project) -> Project:
        candidate = project.model_copy(update={'revision': project.revision + 1})
        with Session(self.engine) as session:
            result = session.execute(update(ProjectRow).where(
                ProjectRow.id == project.id,
                ProjectRow.revision == project.revision,
            ).values(revision=candidate.revision, payload=candidate.model_dump_json()))
            if result.rowcount != 1:
                if session.get(ProjectRow, project.id) is None:
                    raise NotFound('Project not found')
                raise Conflict('Revision conflict: reload the project before saving.')
            session.commit()
        return candidate
