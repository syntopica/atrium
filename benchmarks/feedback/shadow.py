"""Bound the intervention on a frozen ranking."""


def shadow(order: list[str], kinds: dict[str, str], preferred: str | None) -> list[str]:
    """Promote the first eligible candidate by one position, including 11 to 10."""
    result = order.copy()
    for i in range(1, min(len(order), 11)):
        if kinds[order[i]] == preferred and kinds[order[i - 1]] != preferred:
            result[i - 1], result[i] = result[i], result[i - 1]
            break
    return result
