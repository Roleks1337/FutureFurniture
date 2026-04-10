"""
Parts 2D extraction endpoint.
POST /api/step/parts-2d
"""
import json
import logging
import os
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException

from models.schemas import Parts2DRequest, Parts2DResponse, Parts2DGroup
from services.svg_generator import generate_part_svg

logger = logging.getLogger(__name__)
router = APIRouter()

UPLOADS_DIR = Path(os.getenv("UPLOADS_DIR", "./uploads"))


def _load_geometry(job_id: str) -> dict:
    geom_path = UPLOADS_DIR / job_id / "geometry.json"
    if not geom_path.exists():
        raise HTTPException(status_code=404, detail=f"Geometria dla job {job_id} nie znaleziona.")
    with open(geom_path) as f:
        return json.load(f)


def _load_step_solid(step_path: str, part_index: int):
    """Load a specific solid from STEP file."""
    try:
        import cadquery as cq
        result = cq.importers.importStep(step_path)
        solids = result.solids().vals()
        if part_index < len(solids):
            return solids[part_index]
    except Exception as e:
        logger.error(f"Failed to load solid {part_index}: {e}")
    return None


@router.post("/parts-2d", response_model=Parts2DResponse)
async def generate_parts_2d(request: Parts2DRequest):
    """Generate 2D SVG drawings for each group of parts."""
    geometry = _load_geometry(request.jobId)
    step_path = UPLOADS_DIR / request.jobId / "model.step"

    groups = geometry.get("groups", [])
    parts = geometry.get("parts", [])

    if not groups:
        raise HTTPException(status_code=400, detail="Brak grup części. Czy plik STEP został poprawnie przetworzony?")

    # Filter groups if specific part indices requested
    if request.partIndices:
        groups = [
            g for g in groups
            if any(idx in request.partIndices for idx in g["partIndices"])
        ]

    result_groups = []

    for group in groups:
        group_id = group["groupId"]
        representative_idx = group["partIndices"][0]
        label = group["label"]
        count = len(group["partIndices"])
        category = group["category"]

        # Generate SVG for representative part
        svg_data = None
        if step_path.exists():
            solid = _load_step_solid(str(step_path), representative_idx)
            if solid is not None:
                try:
                    svg_data = generate_part_svg(solid)
                except Exception as e:
                    logger.error(f"SVG generation failed for group {group_id}: {e}")

        # Fallback SVG from bounding box info
        if svg_data is None:
            part_info = next((p for p in parts if p["partIndex"] == representative_idx), None)
            svg_data = _generate_bbox_svg(part_info, label, count)

        result_groups.append(Parts2DGroup(
            groupId=group_id,
            label=label,
            count=count,
            category=category,
            svgData=svg_data,
            partIndices=group["partIndices"],
        ))

    return Parts2DResponse(groups=result_groups)


def _generate_bbox_svg(part_info: Optional[dict], label: str, count: int) -> str:
    """Generate a minimal labeled SVG when 3D data is unavailable."""
    w, h = 400, 300
    if part_info:
        bbox = part_info.get("bbox", {})
        bw = bbox.get("xsize", 100)
        bh = bbox.get("ysize", 60)
        bd = bbox.get("zsize", 30)
        dims_text = f"{bw:.0f}×{bh:.0f}×{bd:.0f} mm"
    else:
        dims_text = "—"

    cat_colors = {"panel": "#E8D5B7", "connector": "#B8D4E8", "other": "#D4E8B8"}
    cat = part_info.get("category", "other") if part_info else "other"
    fill = cat_colors.get(cat, "#E8E8E8")

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <rect width="{w}" height="{h}" fill="#FAFAF8"/>
  <rect x="80" y="60" width="240" height="140" rx="8" fill="{fill}" stroke="#1A1A1A" stroke-width="2"/>
  <text x="200" y="145" text-anchor="middle" font-family="Arial" font-size="48" font-weight="bold" fill="#1A1A1A">{label}</text>
  <text x="200" y="240" text-anchor="middle" font-family="Arial" font-size="14" fill="#666">{dims_text}</text>
  {f'<text x="360" y="90" text-anchor="middle" font-family="Arial" font-size="18" font-weight="bold" fill="#1A1A1A">×{count}</text>' if count > 1 else ''}
</svg>'''
