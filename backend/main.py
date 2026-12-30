"""FastAPI backend serving verified KSCST SPP data for the FundScope dashboard."""
import os
import re
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.analytics import (
    get_college_list,
    get_college_profile,
    get_dataset_overview,
    get_department_distribution,
    get_district_distribution,
    get_projects_by_series,
    get_top_colleges,
)
from backend.chat_agent import run_funding_agent
from backend.rag import CHROMA_DIR, CHUNKS_PATH

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"

app = FastAPI(title="FundScope API", version="1.0.0")

allowed_origins = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:3000,*").split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    query: str


@app.get("/health")
def health():
    rag_mode = "chromadb" if CHROMA_DIR.exists() else "local_chunks" if CHUNKS_PATH.is_file() else "unavailable"
    return {
        "status": "ok",
        "service": "FundScope API",
        "processed_data_ready": (PROCESSED_DIR / "projects_extracted.csv").exists(),
        "chroma_ready": CHROMA_DIR.exists(),
        "chunks_ready": CHUNKS_PATH.is_file(),
        "rag_mode": rag_mode,
    }


@app.get("/api/dashboard")
def dashboard():
    overview = get_dataset_overview()
    series_data = get_projects_by_series()
    return {
        "overview": overview,
        "series_distribution": series_data.get("results", []),
        "department_distribution": get_department_distribution(),
        "district_distribution": get_district_distribution(),
        "top_colleges": get_top_colleges(limit=10),
        "sources": series_data.get("sources", []),
        "data_note": (
            "All metrics are computed directly from verified KSCST SPP PDF records (40S-49S). "
            "Released amounts remain 'Data unavailable' where distinct NEFT/release columns are not yet parsed."
        ),
    }


@app.get("/api/projects")
def list_projects(
    spp_series: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    proj_path = PROCESSED_DIR / "projects_extracted.csv"
    if not proj_path.exists():
        raise HTTPException(status_code=404, detail="Processed dataset not found.")

    df = pd.read_csv(proj_path)
    if spp_series:
        df = df[df["spp_series"].str.upper() == spp_series.strip().upper()]
    if search:
        q = search.strip()
        mask = (
            df["project_ref"].fillna("").str.contains(q, case=False, regex=False)
            | df["college_name"].fillna("").str.contains(q, case=False, regex=False)
            | df["department"].fillna("").str.contains(q, case=False, regex=False)
            | df["source_pdf"].fillna("").str.contains(q, case=False, regex=False)
        )
        df = df[mask]

    total = int(len(df))
    cols = [
        "spp_series",
        "academic_year",
        "project_ref",
        "college_name",
        "district",
        "department",
        "sanctioned_amount",
        "sanctioned_amount_source",
        "released_amount",
        "source_pdf",
        "page_number",
        "sanctioned_page_number",
        "sanctioned_source_context",
        "is_duplicate_ref_in_series",
        "needs_verification",
    ]
    page = df.iloc[offset : offset + limit][cols].copy()
    # Convert to object dtype before replacing NaN with None so JSON serialization never fails on NaN
    page = page.astype(object).where(pd.notna(page), None)

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": page.to_dict(orient="records"),
    }


@app.post("/api/chat")
def chat(req: ChatRequest):
    query = req.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    try:
        return run_funding_agent(query)
    except (FileNotFoundError, OSError, pd.errors.ParserError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail=f"FundScope could not read processed KSCST records ({type(exc).__name__}).",
        ) from exc


@app.get("/api/colleges")
def list_colleges():
    return {"items": get_college_list()}


@app.get("/api/colleges/profile")
def college_profile(name: str = Query(...)):
    res = get_college_profile(name)
    if res.get("status") != "ok":
        raise HTTPException(status_code=404, detail="College not found")
    return res


@app.get("/api/colleges/compare")
def compare_colleges(a: str = Query(...), b: str = Query(...)):
    return {"college_a": get_college_profile(a), "college_b": get_college_profile(b)}


@app.get("/api/reports/export")
def export_report(kind: str = Query(default="inventory", pattern="^(inventory|projects)$")):
    filename = "pdf_inventory.csv" if kind == "inventory" else "projects_extracted.csv"
    file_path = PROCESSED_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"{filename} not found.")
    return FileResponse(path=str(file_path), filename=filename, media_type="text/csv")


@app.post("/api/upload/preview")
async def preview_pdf_upload(file: UploadFile = File(...)):
    import pymupdf
    content = await file.read()
    doc = pymupdf.open(stream=content, filetype="pdf")
    ref_re = re.compile(r"\b(\d{2}S_[A-Z0-9]+_[A-Z0-9]+)\b")
    existing_df = pd.read_csv(PROCESSED_DIR / "projects_extracted.csv")
    existing_refs = set(existing_df["project_ref"].dropna().astype(str))

    preview_rows = []
    for idx in range(len(doc)):
        txt = doc[idx].get_text("text") or ""
        for m in ref_re.finditer(txt):
            ref = m.group(1)
            preview_rows.append({
                "project_ref": ref,
                "page_number": idx + 1,
                "source_pdf": file.filename,
                "is_duplicate": ref in existing_refs,
                "needs_verification": True,
            })
            if len(preview_rows) >= 50:
                break
        if len(preview_rows) >= 50:
            break
    doc.close()
    return {
        "filename": file.filename,
        "total_previewed": len(preview_rows),
        "duplicates_found": sum(1 for r in preview_rows if r["is_duplicate"]),
        "rows": preview_rows,
    }


# Serve built Vite frontend (frontend/dist) from the same FastAPI service
FRONTEND_DIST = ROOT / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
