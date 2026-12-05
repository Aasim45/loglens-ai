from pathlib import Path
from backend.parser import analyze_logs
from backend.correlator import correlate_with_diff
from backend.llm_brief import generate_incident_brief

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"

BENCHMARK_CASES = [
    {
        "id": "incident_1",
        "name": "DB Connection Pool Exhaustion",
        "log_file": SAMPLE_DIR / "incident_1_db_pool.log",
        "diff_file": SAMPLE_DIR / "incident_1.diff",
        "expected_suspect_file": "db/config.py",
    },
    {
        "id": "incident_2",
        "name": "Auth Middleware NoneType Crash",
        "log_file": SAMPLE_DIR / "incident_2_auth_npe.log",
        "diff_file": SAMPLE_DIR / "incident_2.diff",
        "expected_suspect_file": "auth/middleware.py",
    },
]


def run_benchmark() -> dict:
    results = []
    suspect_hits = 0
    grounding_scores = []

    for case in BENCHMARK_CASES:
        log_text = case["log_file"].read_text(encoding="utf-8")
        diff_text = case["diff_file"].read_text(encoding="utf-8")

        parsed = analyze_logs(log_text)
        corr = correlate_with_diff(diff_text, parsed["templates"], parsed["parsed_lines"])
        ai_out = generate_incident_brief(
            parsed_lines=parsed["parsed_lines"],
            templates=parsed["templates"],
            spike_window=parsed["spike_window"],
            diff_correlation=corr,
            diff_text=diff_text,
        )

        predicted_suspect = (ai_out["brief"].get("suspect_file") or "").lstrip("./")
        expected_suspect = case["expected_suspect_file"].lstrip("./")
        suspect_correct = predicted_suspect == expected_suspect or corr["suspect_file"] == expected_suspect

        if suspect_correct:
            suspect_hits += 1

        g_rate = ai_out["citation_verification"]["citation_grounding_rate_pct"]
        grounding_scores.append(g_rate)

        results.append({
            "case_id": case["id"],
            "name": case["name"],
            "expected_suspect": expected_suspect,
            "correlator_suspect": corr["suspect_file"],
            "llm_suspect": predicted_suspect,
            "suspect_match": suspect_correct,
            "citation_grounding_rate_pct": g_rate,
            "spike_minute": parsed["spike_window"]["peak_minute"] if parsed["spike_window"] else None,
        })

    total = len(BENCHMARK_CASES)
    return {
        "cases_evaluated": total,
        "suspect_file_recall_pct": round((suspect_hits / total) * 100.0, 1) if total else 0.0,
        "avg_citation_grounding_rate_pct": round(sum(grounding_scores) / len(grounding_scores), 1) if grounding_scores else 0.0,
        "results": results,
    }