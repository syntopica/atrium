"""Whether a blob is a PNG with no room for text."""

import struct

SIGNATURE = b"\x89PNG\r\n\x1a\n"
PIXEL_CHUNKS = (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND")


def is_pixels_only_png(data: bytes) -> bool:
    """Accept only pixel chunks, complete, with nothing after ``IEND``."""
    if not data.startswith(SIGNATURE):
        return False
    offset = len(SIGNATURE)
    while offset + 12 <= len(data):
        length, kind = struct.unpack(">I4s", data[offset : offset + 8])
        if kind not in PIXEL_CHUNKS:
            return False
        offset += 12 + length
        if kind == b"IEND":
            return offset == len(data)
    return False
