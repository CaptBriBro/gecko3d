from dataclasses import dataclass
from pathlib import Path
import os


@dataclass(frozen=True)
class Settings:
    database_url: str
    frontend: Path
    allowed_hosts: tuple[str, ...] = ('127.0.0.1', 'localhost', 'testserver')
    max_pdf_bytes: int = 12_000_000
    organic_data: Path | None = None

    @classmethod
    def load(cls, database_url=None, frontend=None):
        root = Path(__file__).resolve().parents[3]
        data = Path(os.environ.get('FORMA_DATA', root / 'data')).resolve()
        data.mkdir(parents=True, exist_ok=True)
        return cls(database_url or os.environ.get('FORMA_DATABASE_URL', 'sqlite:///' + str(data / 'projects.sqlite3')),
                   Path(frontend or root / 'frontend' / 'build'), organic_data=data / 'organic')
