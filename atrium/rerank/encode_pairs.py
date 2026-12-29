"""Tokenize query-text pairs without reading a long text to its end."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tokenizers import Encoding, Tokenizer

_HEAD_CHARS = 8192


def encode_pairs(
    tokenizer: "Tokenizer", query: str, texts: list[str], max_len: int
) -> "list[Encoding]":
    """Return the encodings of whole texts, reading only their heads when those suffice.

    The tokenizer reads a text to its end before it truncates: one history
    record of 4.9 million characters took 2.6 s against 0.1 s for its head, with
    the same score (2026-12-29). A head that leaves room in the model, such as a
    long run of spaces, says nothing about the rest, so the texts are read whole.
    """
    whole = [(query, text) for text in texts]
    if all(len(text) <= _HEAD_CHARS for text in texts):
        return tokenizer.encode_batch(whole)
    encodings = tokenizer.encode_batch([(query, text[:_HEAD_CHARS]) for text in texts])
    for text, encoding in zip(texts, encodings, strict=True):
        if len(text) > _HEAD_CHARS and sum(encoding.attention_mask) < max_len:
            return tokenizer.encode_batch(whole)
    return encodings
