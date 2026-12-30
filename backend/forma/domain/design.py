"""LLM suggestions are untrusted drafts, never executable code or verified specifications."""
from typing import Literal
from pydantic import Field
from .models import Model, Project
from .documents import RegionBox, PageRegion


class SourceRef(Model):
    document: str
    page: int = Field(ge=1)
    excerpt: str = Field(max_length=1000)
    box: RegionBox | None = None


class DraftPad(Model):
    """Optional, evidence-backed padstack suggestion. Never fabrication-ready."""
    kind: Literal['smd','thru_hole']
    shape: Literal['circle','rect']
    width: float = Field(gt=0,le=100)
    length: float = Field(gt=0,le=100)
    drill: float | None = Field(default=None,gt=0,le=100)
    rotation: float = Field(default=0,ge=-360,le=360)
    side: Literal['front','back','both']
    source: SourceRef


class DraftPin(Model):
    number: str
    name: str
    kind: Literal['power_in','power_out','ground','input','output','bidirectional','passive','unknown']
    voltage: float | None = Field(ge=0, le=1000)
    x: float | None
    y: float | None
    source: SourceRef | None
    pad: DraftPad | None = None


class DraftPort(Model):
    name: str
    side: Literal['front','back','left','right']
    offset: float | None
    width: float | None = Field(gt=0, le=500)
    height: float | None = Field(gt=0, le=500)
    bottom: float | None = Field(ge=0, le=500)
    source: SourceRef | None


class DraftComponent(Model):
    key: str = Field(min_length=1,max_length=80)
    name: str = Field(min_length=1,max_length=150)
    document: str
    width: float | None = Field(gt=0,le=500)
    length: float | None = Field(gt=0,le=500)
    height: float | None = Field(gt=0,le=200)
    pcb_thickness: float | None = Field(gt=0,le=20)
    sources: list[SourceRef] = Field(max_length=20)
    pins: list[DraftPin] = Field(max_length=100)
    ports: list[DraftPort] = Field(max_length=10)


class DraftInstance(Model):
    key: str = Field(min_length=1,max_length=80)
    component: str
    label: str
    x: float = Field(ge=-500,le=500)
    y: float = Field(ge=-500,le=500)
    rotation: Literal[0,90,180,270]


class DraftEndpoint(Model):
    instance: str
    pin: str


class DraftNet(Model):
    name: str
    endpoints: list[DraftEndpoint] = Field(min_length=2,max_length=20)
    rationale: str


class DesignDraft(Model):
    name: str = Field(min_length=1,max_length=150)
    summary: str
    components: list[DraftComponent] = Field(min_length=1,max_length=12)
    instances: list[DraftInstance] = Field(min_length=1,max_length=16)
    nets: list[DraftNet] = Field(max_length=60)
    questions: list[str] = Field(max_length=50)
    warnings: list[str] = Field(max_length=50)


class DocumentSummary(Model):
    id: str
    filename: str
    page_count: int
    selected_pages: list[int]
    sha256: str | None = Field(default=None,pattern=r"^[0-9a-f]{64}$")
    regions: list[PageRegion] = Field(default_factory=list,max_length=8)


class DesignProposal(Model):
    draft: DesignDraft
    documents: list[DocumentSummary]
    method: Literal['pcb','perfboard','jumper']
    model: str


class DesignReview(Model):
    proposal: DesignProposal
    acknowledged: bool = False


class DesignResult(Model):
    project: Project
    assembly: dict
    base_hash: str
    result_hash: str


class PromptPackage(Model):
    system: str
    user: str
    documents: list[DocumentSummary]
    method: Literal['pcb','perfboard','jumper']
    images: list[str] = Field(default_factory=list)


class ReviewRequest(Model):
    proposal: DesignProposal
    project: Project
    acknowledged: bool = False


class DesignApplyRequest(ReviewRequest):
    base_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    result_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
