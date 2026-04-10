"""
AI service for generating assembly step instructions via Google Gemini.
"""
import json
import logging
import os
import base64
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

try:
    from google import genai
    from google.genai import types
    GEMINI_AVAILABLE = bool(GEMINI_API_KEY and GEMINI_API_KEY != "AIza...")
except ImportError:
    logger.warning("google-genai not installed. Run: pip install google-genai")
    GEMINI_AVAILABLE = False


ASSEMBLY_PROMPT_TEMPLATE = """
Jesteś ekspertem od instrukcji montażu mebli (w stylu IKEA).

Masz listę {n} części mebla:
{parts_summary}

Wygeneruj sekwencję kroków montażu jako tablicę JSON. Każdy krok to jedno połączenie (1-2 nowe części dołączane do reszty).

Zwróć TYLKO poprawny JSON w tej strukturze (bez dodatkowego tekstu):
[
  {{
    "stepNumber": 1,
    "title": "Krótki tytuł montażu (max 50 znaków)",
    "description": "Opis co i jak się łączy, jakie elementy użyć (1-2 zdania)",
    "partIndices": [0, 5],
    "partRoles": {{"0": "panel boczny lewy", "5": "konfirmat"}},
    "contextPartIndices": []
  }}
]

Zasady:
- Każdy krok = 1-2 nowe części (partIndices)
- Wcześniej zmontowane części = kontekst (contextPartIndices)
- Zacznij od największych elementów strukturalnych (panele)
- Łaczniki (śruby, kołki, konfirmaty) dołącz wraz z panelem który łączą
- Opis po polsku
"""


def _build_parts_summary(parts: List[Dict]) -> str:
    lines = []
    categories = {"panel": "Panel/płyta", "connector": "Łącznik (śruba/kołek/konfirmat)", "other": "Inny element"}
    for p in parts:
        bbox = p.get("bbox", {})
        dims = f"{bbox.get('xsize', 0):.0f}×{bbox.get('ysize', 0):.0f}×{bbox.get('zsize', 0):.0f}mm"
        cat = categories.get(p.get("category", "other"), "element")
        vol = p.get("volume", 0)
        lines.append(f"  Część {p['partIndex']}: {cat}, wymiary={dims}, objętość={vol:.0f}mm³")
    return "\n".join(lines)


def generate_assembly_steps(
    parts: List[Dict],
    screenshot_base64: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Generate assembly steps using Gemini AI."""

    if not GEMINI_AVAILABLE:
        logger.warning("Gemini not available, generating fallback steps")
        return _generate_fallback_steps(parts)

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        parts_summary = _build_parts_summary(parts)
        prompt = ASSEMBLY_PROMPT_TEMPLATE.format(n=len(parts), parts_summary=parts_summary)

        contents = [prompt]
        if screenshot_base64:
            # Add 3D screenshot as visual context
            image_data = base64.b64decode(screenshot_base64)
            contents = [
                types.Part.from_bytes(data=image_data, mime_type="image/png"),
                prompt,
            ]

        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction="Jesteś ekspertem od instrukcji montażu mebli. Odpowiadaj zawsze poprawnym JSON.",
                temperature=0.3,
            )
        )

        text = response.text.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        text = text.strip().rstrip("```")

        steps = json.loads(text)
        logger.info(f"Generated {len(steps)} assembly steps via Gemini")
        return steps

    except Exception as e:
        logger.error(f"Gemini API error: {e}")
        return _generate_fallback_steps(parts)


def _generate_fallback_steps(parts: List[Dict]) -> List[Dict[str, Any]]:
    """Generate basic assembly steps when AI is unavailable."""
    panels = [p for p in parts if p.get("category") == "panel"]
    connectors = [p for p in parts if p.get("category") == "connector"]
    others = [p for p in parts if p.get("category") == "other"]

    steps = []
    assembled = []
    step_num = 1

    # Step 1: place largest panel (base/bottom)
    if panels:
        panel = panels[0]
        steps.append({
            "stepNumber": step_num,
            "title": "Przygotowanie podstawy",
            "description": f"Połóż główny panel (część {panel['partIndex']}) na płaskiej powierzchni.",
            "partIndices": [panel["partIndex"]],
            "partRoles": {str(panel["partIndex"]): "panel bazowy"},
            "contextPartIndices": [],
        })
        assembled.append(panel["partIndex"])
        step_num += 1

    # Subsequent panels
    for panel in panels[1:]:
        connector_indices = [c["partIndex"] for c in connectors[:2]]
        steps.append({
            "stepNumber": step_num,
            "title": f"Montaż panelu {step_num}",
            "description": f"Przymocuj część {panel['partIndex']} do zmontowanych elementów za pomocą łączników.",
            "partIndices": [panel["partIndex"]] + connector_indices[:2],
            "partRoles": {
                str(panel["partIndex"]): "panel",
                **{str(c): "łącznik" for c in connector_indices[:2]},
            },
            "contextPartIndices": list(assembled),
        })
        assembled.append(panel["partIndex"])
        assembled.extend(connector_indices[:2])
        step_num += 1

    return steps
