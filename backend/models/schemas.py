from pydantic import BaseModel
from typing import List, Dict, Any, Optional


class BoundingBox(BaseModel):
    xmin: float
    xmax: float
    ymin: float
    ymax: float
    zmin: float
    zmax: float
    xsize: float
    ysize: float
    zsize: float


class PartInfo(BaseModel):
    partIndex: int
    category: str  # "panel" | "connector" | "other"
    volume: float
    bbox: BoundingBox


class PartGroup(BaseModel):
    groupId: int
    label: str
    partIndices: List[int]
    category: str
    volume: float
    bbox: BoundingBox
    svgData: Optional[str] = None
    count: int = 1

    @property
    def count(self) -> int:
        return len(self.partIndices)


class MeshData(BaseModel):
    partIndex: int
    vertices: List[float]
    normals: List[float]
    indices: List[int]
    color: str


class GeometryResponse(BaseModel):
    jobId: str
    partCount: int
    parts: List[Dict[str, Any]]
    groups: List[Dict[str, Any]]
    meshes: List[Dict[str, Any]]


class UploadResponse(BaseModel):
    jobId: str
    status: str
    message: str


class ProgressResponse(BaseModel):
    percent: int
    stage: str
    message: str
    error: Optional[str] = None


class Parts2DRequest(BaseModel):
    jobId: str
    partIndices: Optional[List[int]] = None


class Parts2DGroup(BaseModel):
    groupId: int
    label: str
    count: int
    category: str
    svgData: str
    partIndices: List[int]


class Parts2DResponse(BaseModel):
    groups: List[Parts2DGroup]


class AssemblyRequest(BaseModel):
    jobId: str
    previewOnly: bool = False
    screenshotBase64: Optional[str] = None


class AssemblyStep(BaseModel):
    stepNumber: int
    title: str
    description: str
    partIndices: List[int]
    partRoles: Dict[str, str]
    contextPartIndices: List[int]
    svgData: Optional[str] = None


class AssemblyResponse(BaseModel):
    steps: List[AssemblyStep]
    previewSvg: Optional[str] = None
    totalParts: int
