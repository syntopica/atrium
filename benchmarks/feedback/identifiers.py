"""Validate deidentified keys."""


def identifiers(values: object) -> set[str]:
    """Require a list of distinct opaque identifiers."""
    if (
        not isinstance(values, list)
        or any(
            not isinstance(value, str) or not value or value.strip() != value for value in values
        )
        or len(set(values)) != len(values)
    ):
        raise ValueError("Invalid or duplicate identifier")
    return set(values)
