"""Composition root: instantiate each service once, inject dependencies explicitly."""
import tempfile
from dataclasses import dataclass
from pathlib import Path
from .config import Settings
from ..repositories.projects import ProjectRepository
from ..services.projects import ProjectService
from ..services.catalog import ComponentCatalog
from ..services.datasheets import DatasheetService
from ..services.electronics import CircuitService
from ..services.enclosure import EnclosureService
from ..services.cad import CadService
from ..services.assembly import AssemblyService
from ..services.layout import LayoutService
from ..services.design import DesignService
from ..services.assistant import ProjectAssistantService
from ..services.document_context import DocumentContextService
from ..llm.registry import ProviderRegistry
from ..services.schematic import SchematicService
from ..services.manufacturing import ManufacturingService
from ..repositories.library import LibraryRepository
from ..assembly.step import StepGeometry
from ..services.library import LibraryService
from ..repositories.documents import DocumentRepository
from ..services.document_archive import DocumentArchive
from ..services.component_builder import ComponentBuilder
from ..services.placement import PlacementService
from ..services.mechanical import MechanicalService
from ..services.joints import JointService
from ..services.templates import TemplateService
from ..services.firmware import FirmwareService


@dataclass(frozen=True)
class Services:
    projects: ProjectService
    catalog: ComponentCatalog
    datasheets: DatasheetService
    circuits: CircuitService
    enclosures: EnclosureService
    cad: CadService
    assembly: AssemblyService
    providers: ProviderRegistry
    design: DesignService
    layout: LayoutService
    schematic: SchematicService
    manufacturing: ManufacturingService
    library: LibraryService
    assistant: ProjectAssistantService
    archive: DocumentArchive
    builder: ComponentBuilder
    placement: PlacementService
    mechanical: MechanicalService
    joints: JointService
    templates: TemplateService
    firmware: FirmwareService

    @classmethod
    def build(cls, settings: Settings):
        catalog = ComponentCatalog()
        circuits= CircuitService(); cad=CadService()
        projects=ProjectRepository(settings.database_url); repo=LibraryRepository(projects.engine);step=StepGeometry(repo);library=LibraryService(repo,step)
        providers=ProviderRegistry.load(); layout=LayoutService(circuits); assembly=AssemblyService(circuits,cad,layout,step)
        documents=DocumentContextService(settings.max_pdf_bytes); enclosures=EnclosureService(layout)
        return cls(ProjectService(projects, catalog),
                   catalog, DatasheetService(settings.max_pdf_bytes), circuits,
                   enclosures, cad, assembly, providers,
                   DesignService(documents,providers,assembly),layout,SchematicService(),ManufacturingService(layout,circuits),library,ProjectAssistantService(documents,providers,assembly,cad,enclosures),DocumentArchive(DocumentRepository(projects.engine),settings.max_pdf_bytes),ComponentBuilder(library),PlacementService(layout),MechanicalService(),JointService(),TemplateService(),FirmwareService(settings.organic_data.parent / 'firmware' if settings.organic_data else Path(tempfile.gettempdir()) / 'forma-firmware'))
