"""
Assembly analysis endpoint.
POST /api/step/assembly-analysis
"""
import json
import logging
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException

from models.schemas import AssemblyRequest, AssemblyResponse, AssemblyStep
from services.ai_service import generate_assembly_steps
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


def _generate_step_svg(step_data: dict, all_solids: list, width=600, height=400) -> str:
    """Generate exploded-view SVG for an assembly step."""
    part_indices = step_data.get("partIndices", [])
    context_indices = step_data.get("contextPartIndices", [])

    # Build a simple multi-part SVG showing new parts highlighted
    w, h = width, height
    svg_parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">']
    svg_parts.append(f'<rect width="{w}" height="{h}" fill="#FAFAF8"/>')

    step_num = step_data.get("stepNumber", 1)
    title = step_data.get("title", "")
    description = step_data.get("description", "")

    # Context parts (grey)
    ctx_label = ", ".join(str(i) for i in context_indices[:5])
    if ctx_label:
        svg_parts.append(f'<text x="20" y="30" font-family="Arial" font-size="11" fill="#999">Kontekst: części {ctx_label}</text>')

    # Main parts highlighted
    colors = ["#FFD700", "#FF8C00", "#32CD32", "#00BFFF", "#FF69B4"]
    for idx, pi in enumerate(part_indices[:4]):
        color = colors[idx % len(colors)]
        role = step_data.get("partRoles", {}).get(str(pi), f"część {pi}")
        x = 60 + idx * 130
        y_box = 80
        svg_parts.append(
            f'<rect x="{x}" y="{y_box}" width="110" height="110" rx="6" '
            f'fill="{color}" fill-opacity="0.3" stroke="{color}" stroke-width="2.5"/>'
        )
        svg_parts.append(
            f'<text x="{x+55}" y="{y_box+60}" text-anchor="middle" '
            f'font-family="Arial" font-size="28" font-weight="bold" fill="#333">{pi}</text>'
        )
        svg_parts.append(
            f'<text x="{x+55}" y="{y_box+85}" text-anchor="middle" '
            f'font-family="Arial" font-size="10" fill="#555">{role[:18]}</text>'
        )

        # Arrow between parts
        if idx > 0:
            ax = x - 14
            svg_parts.append(
                f'<text x="{ax}" y="{y_box+60}" text-anchor="middle" '
                f'font-family="Arial" font-size="20" fill="#888">+</text>'
            )

    # Step title & description
    svg_parts.append(
        f'<text x="{w//2}" y="{h-60}" text-anchor="middle" '
        f'font-family="Arial" font-size="14" font-weight="bold" fill="#222">{title}</text>'
    )
    # Word-wrap description
    words = description.split()
    line, lines = [], []
    for word in words:
        if len(" ".join(line + [word])) > 70:
            lines.append(" ".join(line))
            line = [word]
        else:
            line.append(word)
    if line:
        lines.append(" ".join(line))
    for li, txt in enumerate(lines[:3]):
        svg_parts.append(
            f'<text x="{w//2}" y="{h-38 + li*16}" text-anchor="middle" '
            f'font-family="Arial" font-size="11" fill="#555">{txt}</text>'
        )

    svg_parts.append("</svg>")
    return "\n".join(svg_parts)


@router.post("/assembly-analysis", response_model=AssemblyResponse)
async def analyze_assembly(request: AssemblyRequest):
    """Generate assembly instructions with optional AI step generation."""
    geometry = _load_geometry(request.jobId)
    parts = geometry.get("parts", [])

    if not parts:
        raise HTTPException(status_code=400, detail="Brak danych o częściach.")

    # Preview only: return a single-step SVG of the whole model
    if request.previewOnly:
        preview_svg = _generate_preview_svg(parts, geometry.get("groups", []))
        return AssemblyResponse(
            steps=[],
            previewSvg=preview_svg,
            totalParts=len(parts),
        )

    # Full analysis: generate steps via AI
    raw_steps = generate_assembly_steps(
        parts=parts,
        screenshot_base64=request.screenshotBase64,
    )

    # Generate SVG for each step
    assembly_steps = []
    for step_data in raw_steps:
        svg = _generate_step_svg(step_data, all_solids=[])
        assembly_steps.append(AssemblyStep(
            stepNumber=step_data["stepNumber"],
            title=step_data["title"],
            description=step_data["description"],
            partIndices=step_data["partIndices"],
            partRoles=step_data.get("partRoles", {}),
            contextPartIndices=step_data.get("contextPartIndices", []),
            svgData=svg,
        ))

    # Cache steps to disk
    steps_path = UPLOADS_DIR / request.jobId / "assembly_steps.json"
    with open(steps_path, "w", encoding="utf-8") as f:
        json.dump([s.dict() for s in assembly_steps], f, ensure_ascii=False, indent=2)

    return AssemblyResponse(
        steps=assembly_steps,
        previewSvg=None,
        totalParts=len(parts),
    )


@router.get("/assembly-analysis/{job_id}")
async def get_cached_assembly(job_id: str):
    """Return cached assembly steps if already generated."""
    steps_path = UPLOADS_DIR / job_id / "assembly_steps.json"
    if not steps_path.exists():
        raise HTTPException(status_code=404, detail="Instrukcja montażu nie została jeszcze wygenerowana.")
    with open(steps_path, encoding="utf-8") as f:
        return json.load(f)


def _generate_preview_svg(parts: list, groups: list, width=800, height=500) -> str:
    """Quick preview SVG showing all parts as labeled boxes."""
    w, h = width, height
    cols = min(6, len(groups) or 1)
    box_w, box_h = 110, 80
    margin = 16
    labels = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    cat_colors = {"panel": "#E8D5B7", "connector": "#B8D4E8", "other": "#D4E8B8"}

    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
           f'<rect width="{w}" height="{h}" fill="#F5F3EF"/>',
           f'<text x="{w//2}" y="36" text-anchor="middle" font-family="Arial" '
           f'font-size="18" font-weight="bold" fill="#1A1A1A">Przegląd części ({len(parts)})</text>']

    max_cols = min(cols, 6)
    grid_w = (box_w + margin) * max_cols - margin
    start_x = (w - grid_w) // 2

    for i, group in enumerate(groups):
        col = i % max_cols
        row = i // max_cols
        x = start_x + col * (box_w + margin)
        y = 60 + row * (box_h + margin + 20)
        label = group.get("label", labels[i % len(labels)])
        count = len(group.get("partIndices", [1]))
        cat = group.get("category", "other")
        fill = cat_colors.get(cat, "#E8E8E8")

        svg.append(f'<rect x="{x}" y="{y}" width="{box_w}" height="{box_h}" '
                   f'rx="6" fill="{fill}" stroke="#1A1A1A" stroke-width="1.5"/>')
        svg.append(f'<text x="{x + box_w//2}" y="{y + box_h//2 + 10}" text-anchor="middle" '
                   f'font-family="Arial" font-size="32" font-weight="bold" fill="#1A1A1A">{label}</text>')
        if count > 1:
            svg.append(f'<rect x="{x + box_w - 30}" y="{y - 12}" width="36" height="22" '
                       f'rx="11" fill="#1A1A1A"/>')
            svg.append(f'<text x="{x + box_w - 12}" y="{y + 4}" text-anchor="middle" '
                       f'font-family="Arial" font-size="12" font-weight="bold" fill="white">×{count}</text>')

    svg.append("</svg>")
    return "\n".join(svg)
