import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

from routers import upload, parts, assembly, progress

load_dotenv()

app = FastAPI(title="CAD Assembly API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure uploads directory exists
UPLOADS_DIR = Path(os.getenv("UPLOADS_DIR", "./uploads"))
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

app.include_router(upload.router, prefix="/api/step", tags=["upload"])
app.include_router(parts.router, prefix="/api/step", tags=["parts"])
app.include_router(assembly.router, prefix="/api/step", tags=["assembly"])
app.include_router(progress.router, prefix="/api", tags=["progress"])

# Serve uploaded files statically
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

@app.get("/health")
def health():
    return {"status": "ok"}
