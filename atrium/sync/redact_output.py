"""An episode's output as it may leave this computer."""

from typing import Any

from atrium.ingest.join_output_parts import join_output_parts
from atrium.ingest.output_part_names import OUTPUT_PART_NAMES
from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.sync.has_output_shape import has_output_shape
from atrium.sync.redact_strings import redact_strings
from atrium.synthesize.output_items import output_items


def redact_output(output: dict[str, Any]) -> dict[str, Any] | None:
    """Return ``output`` redacted so the server indexes the local text, or ``None``.

    Only the parts the index reads are sent: any other key the model wrote is
    compared with nothing, so it stays here.

    The local index redacts the parts joined, so a label in one part and its
    value in the next are one secret there and none to a pass over each string.
    When the two differ, the joined text goes as title and summary, and nothing
    else of the output. ``None`` keeps the episode here: its parts are not text (`has_output_shape`),
    the title does not survive the joining, a string still holds something to redact,
    or a part alone lost a word that the joined text keeps.
    """
    output = {name: output[name] for name in OUTPUT_PART_NAMES if name in output}
    if not has_output_shape(output):
        return None
    # Older writers stored a list as one string; the server takes only lists.
    output |= {
        name: output_items(output[name])
        for name in ("facts", "open_ends")
        if isinstance(output.get(name), str)
    }
    raw = join_output_parts(output)
    local = redact_sensitive_text(raw)
    sent = redact_strings(output)
    separate = join_output_parts(sent)
    if separate != local:
        # shortcut: compares whole words, so a common word can hold an episode back.
        if (set(raw.split()) - set(separate.split())) & set(local.split()):
            return None
        title = redact_sensitive_text(output.get("title") or "")
        if not local.startswith(title.lstrip()):
            return None
        summary = local.removeprefix(title.lstrip()).removeprefix("\n")
        sent = {"title": title, "summary": summary, "facts": [], "open_ends": []}
    if redact_strings(sent) != sent:
        return None
    return sent if redact_sensitive_text(join_output_parts(sent)) == local else None
