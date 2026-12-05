from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.parser import analyze_logs
from backend.correlator import correlate_with_diff
from backend.llm_brief import generate_incident_brief
from backend.evaluator import run_benchmark

BASE_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = BASE_DIR / "sample_data"
FRONTEND_FILE = BASE_DIR / "frontend" / "index.html"

app = FastAPI(title="LogLens AI", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    logs: str
    git_diff: str = ""


@app.get("/")
def serve_ui():
    if FRONTEND_FILE.exists():
        return FileResponse(FRONTEND_FILE)
    return {"status": "ok", "message": "LogLens AI backend running. Add frontend/index.html for UI."}


@app.get("/samples")
def get_samples():
    return {
        "samples": [
            {
                "id": "incident_1",
                "label": "Incident 1: DB Connection Pool Exhaustion",
                "logs": (SAMPLE_DIR / "incident_1_db_pool.log").read_text(encoding="utf-8"),
                "git_diff": (SAMPLE_DIR / "incident_1.diff").read_text(encoding="utf-8"),
            },
            {
                "id": "incident_2",
                "label": "Incident 2: Auth Middleware NoneType Crash",
                "logs": (SAMPLE_DIR / "incident_2_auth_npe.log").read_text(encoding="utf-8"),
                "git_diff": (SAMPLE_DIR / "incident_2.diff").read_text(encoding="utf-8"),
            },
        ]
    }


@app.post("/analyze")
def analyze_incident(req: AnalyzeRequest):
    parsed = analyze_logs(req.logs)
    corr = correlate_with_diff(req.git_diff, parsed["templates"], parsed["parsed_lines"])
    ai_out = generate_incident_brief(
        parsed_lines=parsed["parsed_lines"],
        templates=parsed["templates"],
        spike_window=parsed["spike_window"],
        diff_correlation=corr,
        diff_text=req.git_diff,
    )
    return {
        "summary": {
            "total_lines": parsed["total_lines"],
            "template_count": len(parsed["templates"]),
            "spike_window": parsed["spike_window"],
        },
        "templates": parsed["templates"],
        "error_timeline": parsed["error_timeline"],
        "parsed_lines": parsed["parsed_lines"],
        "diff_correlation": corr,
        "incident_brief": ai_out["brief"],
        "citation_verification": ai_out["citation_verification"],
    }


@app.get("/eval")
def evaluate():
    return run_benchmark()