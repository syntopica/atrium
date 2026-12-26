"""Carry the permanent erasures of the stored excluded list into the one sent."""


def keep_erasure_marks(stored: bytes, sent: bytes) -> bytes:
    """Return ``sent`` with every ``#erased`` id of ``stored`` it lacks.

    A source set up again, or restored from an older copy, lists fewer
    erasures; taking its list whole would let another computer send one back.
    """
    lines = sent.decode("utf-8").split("\n")
    marks = stored.decode("utf-8").split("\n")
    lost = sorted({line for line in marks if line.startswith("#erased ")} - set(lines))
    if not lost:
        return sent
    kept = [line for line in lines if line]
    # An old client's list has no header, which already makes each id permanent.
    header = [] if kept else ["#erasures-listed"]
    ids = [line.removeprefix("#erased ") for line in lost]
    return "".join(f"{line}\n" for line in [*ids, *kept, *header, *lost]).encode("utf-8")
