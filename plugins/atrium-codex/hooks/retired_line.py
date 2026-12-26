"""Show which decision replaces historical evidence."""


def retired_line(mark: dict) -> str:
    """Render a retirement in the same format as the prompt mod."""
    replacement = mark.get("replaced_by")
    replaced = f"; use {replacement} instead" if replacement else ""
    forgotten = (
        f" {mark['forgotten']} older records about it are forgotten;"
        f" restore with `{mark['restore']}`."
        if mark.get("forgotten")
        else ""
    )
    return (
        f"- RETIRED {mark['since']}: {', '.join(mark['terms'])}{replaced}."
        f" Older evidence naming it describes the past; see `{mark['note']}`.{forgotten}"
    )
