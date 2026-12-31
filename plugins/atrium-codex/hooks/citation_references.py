"""Match standalone paths without accepting basename or substring references."""

import re


def citation_references(candidates: dict, answer: str) -> list:
    """Revalidate each identifier from turn state at the process boundary."""
    pattern = r"(?<![\w./\\-])brain/(?:[A-Za-z0-9._-]+/)*[A-Za-z0-9._-]+\.md(?![\w/\\-]|\.[\w.])"
    references = []
    pair_size = 2
    for path in dict.fromkeys(re.findall(pattern, answer)):
        pair = candidates.get(path)
        if (
            isinstance(pair, list)
            and len(pair) == pair_size
            and isinstance(pair[0], str)
            and re.fullmatch("[0-9a-f]{32}", pair[0])
            and isinstance(pair[1], str)
            and re.fullmatch("[0-9a-f]{64}", pair[1])
        ):
            references.append({"request_id": pair[0], "record_id": pair[1]})
    return references[:50]
