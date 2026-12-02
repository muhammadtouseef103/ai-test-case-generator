"""
FastAPI web app for the AI Test Case Generator.

Run:
    pip install -r requirements.txt
    uvicorn app:app --reload
Then open http://127.0.0.1:8000
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel

from generator import generate, to_csv

app = FastAPI(title="AI Test Case Generator")
INDEX = Path(__file__).with_name("static").joinpath("index.html")


class GenerateRequest(BaseModel):
    requirement: str
    mode: str = "auto"  # auto | ai | rules


@app.get("/", response_class=HTMLResponse)
def index():
    return INDEX.read_text(encoding="utf-8")


@app.post("/api/generate")
def api_generate(req: GenerateRequest):
    try:
        cases, used = generate(req.requirement, req.mode)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:  # AI mode failure when mode == "ai"
        raise HTTPException(status_code=502, detail=f"AI generation failed: {e}")
    return {"mode": used, "count": len(cases), "test_cases": [c.to_row() | {"steps": c.steps} for c in cases]}


@app.post("/api/generate.csv", response_class=PlainTextResponse)
def api_generate_csv(req: GenerateRequest):
    cases, _ = generate(req.requirement, req.mode)
    return PlainTextResponse(to_csv(cases), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=test_cases.csv"})
