import re
from collections import Counter, defaultdict
from drain3 import TemplateMiner
from drain3.template_miner_config import TemplateMinerConfig
from drain3.masking import MaskingInstruction

LOG_PATTERN = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?)\s+"
    r"(?P<level>INFO|WARN|WARNING|ERROR|CRITICAL|FATAL)\s+"
    r"(?P<message>.*)$"
)


def _build_miner() -> TemplateMiner:
    config = TemplateMinerConfig()
    config.drain_sim_th = 0.4
    config.drain_depth = 4
    config.masking_instructions = [
        MaskingInstruction(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", "IP"),
        MaskingInstruction(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}\b", "UUID"),
        MaskingInstruction(r"\b0x[0-9a-fA-F]+\b", "HEX"),
        MaskingInstruction(r"\b\d+\b", "NUM"),
    ]
    return TemplateMiner(config=config)


def analyze_logs(raw_log_text: str) -> dict:
    lines = raw_log_text.splitlines()
    miner = _build_miner()

    parsed_lines = []
    template_hits = defaultdict(
        lambda: {"count": 0, "level": "INFO", "sample_lines": [], "template": ""}
    )
    errors_per_minute = Counter()
    all_minutes = set()

    current_ts = "unknown"
    current_level = "INFO"

    for idx, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped:
            continue

        match = LOG_PATTERN.match(stripped)
        if match:
            current_ts = match.group("timestamp")
            current_level = match.group("level")
            msg = match.group("message")
        else:
            msg = stripped

        minute_bucket = current_ts[:16] if len(current_ts) >= 16 else "unknown"
        if minute_bucket != "unknown":
            all_minutes.add(minute_bucket)

        is_error = current_level in {"ERROR", "CRITICAL", "FATAL", "WARN", "WARNING"}
        if is_error and minute_bucket != "unknown":
            errors_per_minute[minute_bucket] += 1

        parsed_lines.append({
            "line_number": idx,
            "timestamp": current_ts,
            "level": current_level,
            "raw": raw,
        })

        result = miner.add_log_message(msg)
        cluster_id = result["cluster_id"]
        entry = template_hits[cluster_id]
        entry["count"] += 1
        entry["template"] = result["template_mined"]
        if is_error:
            entry["level"] = current_level
        if len(entry["sample_lines"]) < 5:
            entry["sample_lines"].append(idx)

    timeline = [
        {"minute": m, "error_count": errors_per_minute[m]}
        for m in sorted(all_minutes)
    ]

    spike_window = None
    if timeline:
        peak = max(timeline, key=lambda x: x["error_count"])
        avg_errors = sum(x["error_count"] for x in timeline) / len(timeline)
        if peak["error_count"] > 0:
            spike_window = {
                "peak_minute": peak["minute"],
                "peak_errors": peak["error_count"],
                "baseline_avg_per_min": round(avg_errors, 2),
            }

    sorted_templates = sorted(
        [{"cluster_id": cid, **data} for cid, data in template_hits.items()],
        key=lambda x: (x["level"] not in {"ERROR", "CRITICAL", "FATAL"}, -x["count"]),
    )

    return {
        "total_lines": len(lines),
        "parsed_lines": parsed_lines,
        "templates": sorted_templates,
        "error_timeline": timeline,
        "spike_window": spike_window,
    }