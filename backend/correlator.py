import re

DIFF_FILE_RE = re.compile(r"^\+\+\+\s+b/(.+)$")
LOG_FILE_LINE_RE = re.compile(r"\b([a-zA-Z0-9_./-]+\.py):\d+\b")


def correlate_with_diff(diff_text: str, templates: list[dict], parsed_lines: list[dict]) -> dict:
    if not diff_text.strip():
        return {"changed_files": [], "suspect_file": None, "matches": []}

    changed_files = []
    added_lines = []
    removed_lines = []
    current_file = None

    for line in diff_text.splitlines():
        m = DIFF_FILE_RE.match(line.strip())
        if m:
            current_file = m.group(1)
            if current_file not in changed_files:
                changed_files.append(current_file)
        elif line.startswith("+") and not line.startswith("+++"):
            added_lines.append((current_file, line[1:].strip()))
        elif line.startswith("-") and not line.startswith("---"):
            removed_lines.append((current_file, line[1:].strip()))

    log_referenced_files = set()
    for p in parsed_lines:
        for fm in LOG_FILE_LINE_RE.findall(p["raw"]):
            log_referenced_files.add(fm)

    matches = []
    for cf in changed_files:
        cf_norm = cf.lstrip("./")
        direct_ref = any(cf_norm.endswith(ref) or ref.endswith(cf_norm) for ref in log_referenced_files)
        template_hits = sum(
            t["count"]
            for t in templates
            if cf_norm.split("/")[-1].replace(".py", "") in t["template"].lower()
            or cf_norm.lower() in t["template"].lower()
        )
        score = (100 if direct_ref else 0) + template_hits * 10
        matches.append({
            "file": cf_norm,
            "direct_log_reference": direct_ref,
            "template_hits": template_hits,
            "score": score,
        })

    matches.sort(key=lambda x: x["score"], reverse=True)
    suspect_file = matches[0]["file"] if matches and matches[0]["score"] > 0 else (changed_files[0] if changed_files else None)

    return {
        "changed_files": changed_files,
        "suspect_file": suspect_file,
        "added_lines_count": len(added_lines),
        "removed_lines_count": len(removed_lines),
        "matches": matches,
    }