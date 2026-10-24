from __future__ import annotations

import tempfile
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from app.cad_extractor import CadExtractionError, extract
from app.llm_analyzer import analyze
from app.schemas import AnalyzeResponse

load_dotenv()

app = FastAPI(title="CAD Intelligence & Engineering Drawing Analyzer")
templates = Jinja2Templates(directory="templates")

ALLOWED_EXTENSIONS = {".dxf", ".step", ".stp"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
SAMPLE_DIR = Path("sample_files")
SAMPLE_FILES = {"sample.dxf", "sample.step", "malformed.dxf", "malformed.step"}  # explicit allowlist


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.get("/api/sample/{name}")
def get_sample(name: str):
    if name not in SAMPLE_FILES:
        raise HTTPException(status_code=404, detail="Unknown sample file.")
    return FileResponse(SAMPLE_DIR / name)


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_file(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        return JSONResponse(
            status_code=400,
            content=AnalyzeResponse(
                status="error",
                errors=[f"Unsupported file type '{suffix or 'unknown'}'. Supported: .dxf, .step, .stp."],
            ).model_dump(),
        )

    contents = await file.read()
    if not contents:
        return JSONResponse(
            status_code=400,
            content=AnalyzeResponse(status="error", errors=["Uploaded file is empty."]).model_dump(),
        )
    if len(contents) > MAX_FILE_SIZE:
        return JSONResponse(
            status_code=400,
            content=AnalyzeResponse(status="error", errors=["File exceeds the 10 MB limit."]).model_dump(),
        )

    with tempfile.NamedTemporaryFile(suffix=suffix) as tmp:
        tmp.write(contents)
        tmp.flush()
        try:
            extraction = extract(Path(tmp.name), file.filename or f"upload{suffix}")
        except CadExtractionError as exc:
            return JSONResponse(
                status_code=400,
                content=AnalyzeResponse(status="error", errors=[str(exc)]).model_dump(),
            )

    analysis = analyze(extraction)
    return AnalyzeResponse(status="success", extraction=extraction, analysis=analysis)
