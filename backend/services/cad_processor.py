"""
CAD processor service using CadQuery (OpenCASCADE).
Triangulates STEP files and extracts individual solid parts.
"""
import json
import math
import os
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

# CadQuery import — requires conda environment
try:
    import cadquery as cq
    CQ_AVAILABLE = True
except ImportError:
    logger.warning("CadQuery not available. Install via conda: conda install -c conda-forge cadquery")
    CQ_AVAILABLE = False


def _bbox_to_dict(bbox) -> Dict[str, float]:
    return {
        "xmin": bbox.xmin, "xmax": bbox.xmax,
        "ymin": bbox.ymin, "ymax": bbox.ymax,
        "zmin": bbox.zmin, "zmax": bbox.zmax,
        "xsize": bbox.xmax - bbox.xmin,
        "ysize": bbox.ymax - bbox.ymin,
        "zsize": bbox.zmax - bbox.zmin,
    }


def classify_part(volume: float, dims: tuple) -> str:
    """
    Classify a solid as panel, connector, or other.
    - connector: very small volume (screws, dowels, fittings)
    - panel: flat large element (board, shelf, side panel)
    - other: everything else
    """
    sorted_dims = sorted(dims)
    min_dim, mid_dim, max_dim = sorted_dims

    if volume < 5000:
        return "connector"
    if min_dim < 35 and max_dim > 80:
        return "panel"
    return "other"


def are_similar(p1: Dict, p2: Dict, tol: float = 0.15) -> bool:
    """Check if two parts are geometrically similar within tolerance."""
    vol1, vol2 = p1["volume"], p2["volume"]
    if vol1 == 0 or vol2 == 0:
        return False
    vol_ratio = abs(vol1 - vol2) / max(vol1, vol2)
    if vol_ratio > tol:
        return False

    dims1 = sorted([p1["bbox"]["xsize"], p1["bbox"]["ysize"], p1["bbox"]["zsize"]])
    dims2 = sorted([p2["bbox"]["xsize"], p2["bbox"]["ysize"], p2["bbox"]["zsize"]])
    for d1, d2 in zip(dims1, dims2):
        if d1 == 0 or d2 == 0:
            continue
        if abs(d1 - d2) / max(d1, d2) > tol:
            return False
    return True


def group_parts(parts: List[Dict]) -> List[Dict]:
    """Group identical parts (same geometry within 15% tolerance)."""
    groups = []
    ungrouped = list(range(len(parts)))
    labels = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    for i in ungrouped:
        already_grouped = any(i in g["partIndices"] for g in groups)
        if already_grouped:
            continue

        group = {
            "groupId": len(groups),
            "label": labels[len(groups) % len(labels)],
            "partIndices": [i],
            "category": parts[i]["category"],
            "volume": parts[i]["volume"],
            "bbox": parts[i]["bbox"],
            "svgData": None,
        }
        for j in ungrouped:
            if j == i:
                continue
            if are_similar(parts[i], parts[j]):
                group["partIndices"].append(j)

        groups.append(group)

    return groups


def triangulate_step(step_path: str, job_id: str, progress_callback=None) -> Dict[str, Any]:
    """
    Load STEP file and triangulate geometry for Three.js rendering.
    Returns JSON with vertices, normals, indices per solid (for BufferGeometry).
    """
    if not CQ_AVAILABLE:
        raise RuntimeError("CadQuery not installed. Run: conda install -c conda-forge cadquery")

    if progress_callback:
        progress_callback(10, "loading", "Wczytywanie pliku STEP...")

    result = cq.importers.importStep(step_path)

    if progress_callback:
        progress_callback(30, "extracting", "Ekstrakcja solidów...")

    solids = result.solids().vals()
    parts_data = []
    meshes = []

    colors = [
        "#E8D5B7", "#C8B89A", "#D4A76A", "#B8860B",
        "#8B7355", "#D2B48C", "#A0785A", "#CD853F",
    ]

    for i, solid in enumerate(solids):
        if progress_callback:
            pct = 30 + int((i / max(len(solids), 1)) * 40)
            progress_callback(pct, "triangulating", f"Triangulacja części {i+1}/{len(solids)}...")

        try:
            bbox = solid.BoundingBox()
            volume = solid.Volume()
            dims = (bbox.xmax - bbox.xmin, bbox.ymax - bbox.ymin, bbox.zmax - bbox.zmin)
            category = classify_part(volume, dims)

            # Export to STL in memory via temp file
            import tempfile
            with tempfile.NamedTemporaryFile(suffix=".stl", delete=False) as tmp:
                tmp_path = tmp.name

            cq.Shape(solid).exportStl(tmp_path, tolerance=0.5, angularTolerance=0.3)
            vertices, normals, indices = _parse_stl(tmp_path)
            os.unlink(tmp_path)

            meshes.append({
                "partIndex": i,
                "vertices": vertices,
                "normals": normals,
                "indices": indices,
                "color": colors[i % len(colors)],
            })

            parts_data.append({
                "partIndex": i,
                "category": category,
                "volume": volume,
                "bbox": _bbox_to_dict(bbox),
            })

        except Exception as e:
            logger.error(f"Failed to triangulate solid {i}: {e}")
            continue

    if progress_callback:
        progress_callback(75, "grouping", "Grupowanie identycznych części...")

    groups = group_parts(parts_data)

    if progress_callback:
        progress_callback(90, "saving", "Zapisywanie geometrii...")

    return {
        "jobId": job_id,
        "partCount": len(parts_data),
        "parts": parts_data,
        "groups": groups,
        "meshes": meshes,
    }


def _parse_stl(stl_path: str):
    """Parse binary or ASCII STL file → (vertices, normals, indices) as flat float lists."""
    vertices = []
    normals = []
    indices = []
    idx = 0

    with open(stl_path, "rb") as f:
        header = f.read(80)
        is_binary = True
        try:
            # Check if ASCII
            f.seek(0)
            first = f.read(256).decode("ascii", errors="ignore")
            if first.strip().startswith("solid"):
                # Could still be binary — check triangle count
                f.seek(80)
                import struct
                tri_count = struct.unpack("<I", f.read(4))[0]
                expected = 80 + 4 + tri_count * 50
                actual = os.path.getsize(stl_path)
                is_binary = abs(expected - actual) < 100
        except Exception:
            pass

    if is_binary:
        import struct
        with open(stl_path, "rb") as f:
            f.seek(80)
            tri_count = struct.unpack("<I", f.read(4))[0]
            for _ in range(tri_count):
                nx, ny, nz = struct.unpack("<fff", f.read(12))
                for __ in range(3):
                    x, y, z = struct.unpack("<fff", f.read(12))
                    vertices.extend([x, y, z])
                    normals.extend([nx, ny, nz])
                    indices.append(idx)
                    idx += 1
                f.read(2)  # attribute byte count
    else:
        # ASCII STL
        with open(stl_path, "r") as f:
            nx = ny = nz = 0.0
            for line in f:
                line = line.strip()
                if line.startswith("facet normal"):
                    parts = line.split()
                    nx, ny, nz = float(parts[2]), float(parts[3]), float(parts[4])
                elif line.startswith("vertex"):
                    parts = line.split()
                    vertices.extend([float(parts[1]), float(parts[2]), float(parts[3])])
                    normals.extend([nx, ny, nz])
                    indices.append(idx)
                    idx += 1

    return vertices, normals, indices
