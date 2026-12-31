"""Associate curated paths with local structured results for this turn."""

import re


def citation_candidates(payload: dict, candidates: dict) -> None:
    """Mark a path ambiguous permanently when another result claims it."""
    if not re.fullmatch(
        r"mcp__(?:plugin_[\w-]+_)?atrium__(?:atrium_)?context", payload["tool_name"]
    ):
        return
    response = payload.get("tool_response")
    if not isinstance(response, dict) or response.get("isError"):
        return
    result = response.get("structuredContent", response)
    if not isinstance(result, dict) or result.get("served_by") not in ("service", "in_process"):
        return
    request = result.get("request_id")
    evidence = result.get("evidence")
    if (
        not isinstance(request, str)
        or not re.fullmatch("[0-9a-f]{32}", request)
        or not isinstance(evidence, list)
    ):
        return
    for item in evidence:
        if (
            not isinstance(item, dict)
            or item.get("role") != "note"
            or item.get("trust") != "curated"
        ):
            continue
        path = item.get("note_path")
        record = item.get("record_id")
        if (
            isinstance(path, str)
            and re.fullmatch(
                r"brain/(?:[A-Za-z0-9][A-Za-z0-9._-]*/)*[A-Za-z0-9][A-Za-z0-9._-]*\.md", path
            )
            and isinstance(record, str)
            and re.fullmatch("[0-9a-f]{64}", record)
            and candidates.setdefault(path, [request, record]) != [request, record]
        ):
            candidates[path] = None
