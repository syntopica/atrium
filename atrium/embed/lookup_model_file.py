"""Derive, beside a cached model, the graph that looks rows up before dequantizing them."""

import logging
from pathlib import Path

from google.protobuf.message import DecodeError  # type: ignore[import-untyped]

from atrium.embed.lookup_before_dequantize import lookup_before_dequantize
from atrium.embed.write_file_atomically import write_file_atomically


def lookup_model_file(path: str) -> str:
    """Return the path of the derived model, or ``path`` when there is none to use.

    The derived file sits in the original's directory because the external data
    it shares with the original must. It is compared on every load and rewritten
    when it differs, so a stale or damaged one is rebuilt and deleting it is safe.
    The original is never written. A cache that cannot be written, or a file this
    cannot parse, loads as downloaded: same vectors, more memory.
    """
    original = Path(path)
    derived = original.with_name(f"{original.stem}.lookup{original.suffix}")
    try:
        content = lookup_before_dequantize(original.read_bytes())
        if content is None:
            return path
        if not derived.is_file() or derived.read_bytes() != content:
            write_file_atomically(derived, content, original.stat().st_mode & 0o777)
    except (OSError, DecodeError) as error:
        logging.getLogger(__name__).warning(
            "each embedding run uses about 768 MB more: %s not written: %s",
            derived.name,
            type(error).__name__,
        )
        return path
    return str(derived)
