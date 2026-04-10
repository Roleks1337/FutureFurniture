# CAD Assembly — Instrukcje montażu w stylu IKEA

Aplikacja webowa: wgraj plik STEP → vizualizacja 3D + rysunki 2D + instrukcja montażu AI.

## Struktura projektu

```
1/
├── frontend/    # Next.js 16, React Three Fiber, Tailwind
└── backend/     # Python FastAPI, CadQuery, Gemini AI
```

---

## 🚀 Uruchomienie

### 1. Backend (Python)

#### Wymagania: Conda (wymagane dla CadQuery na Windows)

```powershell
# Stwórz środowisko conda
conda create -n cad python=3.11 -y
conda activate cad

# CadQuery przez conda-forge
conda install -c conda-forge cadquery -y

# Opcjonalnie: pythonocc dla HLR (lepsze rysunki SVG)
conda install -c conda-forge pythonocc-core -y

# Pozostałe zależności
cd backend
pip install -r requirements.txt

# Ustaw klucz API Gemini (skopiuj .env.example → .env)
copy .env.example .env
# Edytuj .env i wpisz swój GEMINI_API_KEY

# Uruchom serwer
uvicorn main:app --reload --port 8000
```

Backend dostępny na: http://localhost:8000  
Dokumentacja API: http://localhost:8000/docs

---

### 2. Frontend (Next.js)

```powershell
cd frontend
npm install       # jeśli nie zainstalowane
npm run dev
```

Frontend dostępny na: http://localhost:3000

---

## API Endpoints

| Endpoint | Metoda | Opis |
|---|---|---|
| `/api/step/upload` | POST | Upload pliku STEP |
| `/api/step/geometry/{jobId}` | GET | Pobierz geometrię 3D |
| `/api/progress/{jobId}/stream` | GET | SSE progress stream |
| `/api/step/parts-2d` | POST | Generuj rysunki 2D |
| `/api/step/assembly-analysis` | POST | Generuj instrukcję AI |

---

## Zmienne środowiskowe (backend/.env)

```env
GEMINI_API_KEY=AIza...     # Klucz z https://aistudio.google.com/
UPLOADS_DIR=./uploads       # Katalog przechowywania plików
MAX_FILE_SIZE_MB=50         # Limit rozmiaru pliku
```

> Bez klucza Gemini aplikacja działa z fallback instrukcją (bez AI).

---

## Stack technologiczny

- **Frontend**: Next.js 16, React 19, TypeScript, Tailwind CSS 4, React Three Fiber, Three.js
- **Backend**: Python 3.11, FastAPI, CadQuery (OpenCASCADE), pythonocc-core (HLR)
- **AI**: Google Gemini 2.0 Flash
- **Render 3D**: React Three Fiber + Drei
- **Rysunki 2D**: OpenCASCADE HLR (widok izometryczny IKEA)
