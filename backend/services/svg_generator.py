"""
2D SVG generator using OpenCASCADE Hidden Line Removal (HLR).
Projects 3D solids to isometric IKEA-style 2D drawings.
"""
import logging
import math
import xml.etree.ElementTree as ET
from typing import Optional, Tuple, List
import io

logger = logging.getLogger(__name__)

# IKEA isometric projection direction: (-1, -2, 0.5)
PROJ_DIR = (-1.0, -2.0, 0.5)

try:
    from OCC.Core.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape, HLRBRep_PolyAlgo, HLRBRep_PolyHLRToShape
    from OCC.Core.HLRAlgo import HLRAlgo_Projector
    from OCC.Core.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
    from OCC.Core.BRepAdaptor import BRepAdaptor_Curve
    from OCC.Core.GeomAbs import GeomAbs_Line, GeomAbs_Circle
    from OCC.Core.TopExp import TopExp_Explorer
    from OCC.Core.TopAbs import TopAbs_EDGE
    from OCC.Core.BRep import BRep_Tool
    from OCC.Core.GCPnts import GCPnts_UniformAbscissa
    OCC_AVAILABLE = True
except ImportError:
    logger.warning("pythonocc-core not available. Install via conda: conda install -c conda-forge pythonocc-core")
    OCC_AVAILABLE = False

try:
    import cadquery as cq
    CQ_AVAILABLE = True
except ImportError:
    CQ_AVAILABLE = False


def _normalize(v: tuple) -> tuple:
    mag = math.sqrt(sum(x*x for x in v))
    if mag == 0:
        return (0, 0, 1)
    return tuple(x/mag for x in v)


def _cross(a: tuple, b: tuple) -> tuple:
    return (
        a[1]*b[2] - a[2]*b[1],
        a[2]*b[0] - a[0]*b[2],
        a[0]*b[1] - a[1]*b[0],
    )


def _edges_from_shape(compound) -> list:
    """Extract all edges from an OCC compound shape."""
    edges = []
    if compound is None:
        return edges
    try:
        explorer = TopExp_Explorer(compound, TopAbs_EDGE)
        while explorer.More():
            edges.append(explorer.Current())
            explorer.Next()
    except Exception:
        pass
    return edges


def _edge_to_polyline(edge, num_points: int = 20) -> List[Tuple[float, float]]:
    """Convert OCC edge to list of 2D (x, y) points via uniform sampling."""
    points = []
    try:
        adaptor = BRepAdaptor_Curve(edge)
        first = adaptor.FirstParameter()
        last = adaptor.LastParameter()
        for i in range(num_points):
            t = first + (last - first) * i / (num_points - 1)
            p = adaptor.Value(t)
            points.append((p.X(), p.Y()))
    except Exception:
        pass
    return points


def generate_svg_hlr(shape, width: int = 400, height: int = 300, padding: int = 20) -> str:
    """
    Generate SVG using OpenCASCADE HLR for a given shape.
    Uses IKEA isometric projection direction.
    """
    if not OCC_AVAILABLE:
        logger.warning("OCC not available, falling back to bounding box SVG")
        return _generate_fallback_svg(shape, width, height, padding)

    try:
        # Build projection axis
        dx, dy, dz = _normalize(PROJ_DIR)
        proj_dir = gp_Dir(dx, dy, dz)

        # Up vector perpendicular to projection direction
        up = _normalize((0, 0, 1))
        right = _normalize(_cross(up, (dx, dy, dz)))
        up_corrected = _normalize(_cross((dx, dy, dz), right))
        up_dir = gp_Dir(*up_corrected)

        ax = gp_Ax2(gp_Pnt(0, 0, 0), proj_dir, up_dir)
        projector = HLRAlgo_Projector(ax)

        # Use PolyAlgo (faster) for complex shapes
        algo = HLRBRep_PolyAlgo()
        algo.Shape(shape)
        algo.Projector(projector)
        algo.Update()

        hlr_shapes = HLRBRep_PolyHLRToShape()
        hlr_shapes.Update(algo)

        visible = hlr_shapes.VCompound()
        hidden = hlr_shapes.HCompound()

        visible_edges = _edges_from_shape(visible)
        hidden_edges = _edges_from_shape(hidden)

        all_points = []
        vis_polylines = [_edge_to_polyline(e) for e in visible_edges]
        hid_polylines = [_edge_to_polyline(e) for e in hidden_edges]
        for pl in vis_polylines + hid_polylines:
            all_points.extend(pl)

        if not all_points:
            return _generate_fallback_svg(shape, width, height, padding)

        return _build_svg(vis_polylines, hid_polylines, width, height, padding)

    except Exception as e:
        logger.error(f"HLR generation failed: {e}")
        return _generate_fallback_svg(shape, width, height, padding)


def _build_svg(
    vis_polylines: list, hid_polylines: list,
    width: int, height: int, padding: int
) -> str:
    """Build SVG string from visible and hidden polylines."""
    all_pts = [p for pl in vis_polylines + hid_polylines for p in pl]
    if not all_pts:
        return '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300"></svg>'

    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    range_x = max_x - min_x or 1
    range_y = max_y - min_y or 1

    def to_svg(x, y):
        sx = padding + (x - min_x) / range_x * (width - 2 * padding)
        # Flip Y axis (SVG Y is downward)
        sy = height - padding - (y - min_y) / range_y * (height - 2 * padding)
        return sx, sy

    root = ET.Element("svg", {
        "xmlns": "http://www.w3.org/2000/svg",
        "width": str(width),
        "height": str(height),
        "viewBox": f"0 0 {width} {height}",
    })

    # Background
    ET.SubElement(root, "rect", {
        "width": str(width), "height": str(height),
        "fill": "#FAFAF8",
    })

    # Hidden lines (dashed)
    for polyline in hid_polylines:
        if len(polyline) < 2:
            continue
        pts = [to_svg(*p) for p in polyline]
        d = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        ET.SubElement(root, "path", {
            "d": d,
            "stroke": "#AAAAAA",
            "stroke-width": "0.8",
            "stroke-dasharray": "4,3",
            "fill": "none",
        })

    # Visible lines (solid, bold)
    for polyline in vis_polylines:
        if len(polyline) < 2:
            continue
        pts = [to_svg(*p) for p in polyline]
        d = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        ET.SubElement(root, "path", {
            "d": d,
            "stroke": "#1A1A1A",
            "stroke-width": "1.5",
            "fill": "none",
            "stroke-linejoin": "round",
            "stroke-linecap": "round",
        })

    return ET.tostring(root, encoding="unicode")


def _generate_fallback_svg(shape, width: int = 400, height: int = 300, padding: int = 20) -> str:
    """
    Fallback: generate a simple bounding box SVG when OCC/HLR is unavailable.
    Uses isometric projection manually from bounding box.
    """
    try:
        if CQ_AVAILABLE and shape is not None:
            import cadquery as cq
            bbox = cq.Shape(shape).BoundingBox()
            w = bbox.xmax - bbox.xmin or 10
            h = bbox.ymax - bbox.ymin or 10
            d_val = bbox.zmax - bbox.zmin or 10
        else:
            w, h, d_val = 100, 50, 30
    except Exception:
        w, h, d_val = 100, 50, 30

    # Draw a simple isometric box outline
    cx, cy = width // 2, height // 2
    scale = min((width - 2 * padding) / (w + d_val), (height - 2 * padding) / (h + d_val * 0.5)) * 0.6

    # Isometric unit vectors (screen space)
    ex = (math.cos(math.radians(30)) * scale, -math.sin(math.radians(30)) * scale)   # right
    ey = (-math.cos(math.radians(30)) * scale, -math.sin(math.radians(30)) * scale)  # left (depth)
    ez = (0, -scale)  # up

    def pt(ix, iy, iz):
        """Transform 3D box coords to 2D screen."""
        sx = cx + ix * ex[0] + iy * ey[0]
        sy = cy + ix * ex[1] + iy * ey[1] + iz * ez[1]
        return f"{sx:.1f},{sy:.1f}"

    # 8 corners of bounding box (w along x, h along y=depth, d_val along z)
    p = {
        "000": pt(0, 0, 0), "100": pt(w, 0, 0),
        "110": pt(w, h, 0), "010": pt(0, h, 0),
        "001": pt(0, 0, d_val), "101": pt(w, 0, d_val),
        "111": pt(w, h, d_val), "011": pt(0, h, d_val),
    }

    faces = [
        # top face
        f"M {p['001']} L {p['101']} L {p['111']} L {p['011']} Z",
        # right face
        f"M {p['100']} L {p['101']} L {p['111']} L {p['110']} Z",
        # front-left face
        f"M {p['000']} L {p['100']} L {p['101']} L {p['001']} Z",
    ]

    face_fills = ["#E8E0D0", "#D4C9B0", "#BFB09A"]

    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
    svg += f'<rect width="{width}" height="{height}" fill="#FAFAF8"/>'

    for face, fill in zip(faces, face_fills):
        svg += f'<path d="{face}" fill="{fill}" stroke="#1A1A1A" stroke-width="1.5" stroke-linejoin="round"/>'

    svg += '</svg>'
    return svg


def generate_part_svg(solid, width: int = 400, height: int = 300) -> str:
    """Main entry: generate SVG for a single solid part."""
    if OCC_AVAILABLE:
        return generate_svg_hlr(solid, width, height)
    return _generate_fallback_svg(solid, width, height)
