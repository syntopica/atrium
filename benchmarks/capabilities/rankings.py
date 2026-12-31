"""Collect real lexical and dense orders for a common flat passage inventory."""

import sqlite3
from collections.abc import Iterator
from time import perf_counter
from typing import Any

from atrium.context.lexical_hits import lexical_hits
from atrium.embed.embedder import Embedder
from atrium.embed.query_embedder import query_embedder
from atrium.record import Record
from atrium.retrieve.fuse_ranked import fuse_ranked
from atrium.retrieve.hit import Hit
from atrium.store.write_conversation import write_conversation


def rankings(
    connection: sqlite3.Connection, items: list[dict[str, Any]], questions: list[dict[str, Any]]
) -> Iterator[tuple[dict[str, Any], dict[str, list[str]], dict[str, float], bool]]:
    """Use a dedicated index, one document per excerpt and no gold fields in retrieval."""
    texts = [r["text"] for r in items]
    vectors = Embedder().embed(texts)
    encoder = query_embedder()
    encoder.embed(["warmup"])
    with connection:
        for i, row in enumerate(items):
            key = str(i)
            record = Record(
                key, key, key, "a" * 64, "fixture", "note", row["text"], None, None, None, 0
            )
            write_conversation(connection, key, [record])
    for case in questions:
        query = case["query"]
        start = perf_counter()
        exhausted: set[str] = set()
        words = lexical_hits(
            connection, query, len(items), "words", curated=True, exhausted=exhausted
        )
        split = perf_counter()
        scores = vectors @ encoder.embed([query])[0]
        dense = [
            Hit(
                str(i),
                texts[i],
                float(scores[i]),
                "dense",
                str(i),
                "a" * 64,
                None,
                "fixture",
                "note",
            )
            for i in (-scores).argsort()
        ]
        end = perf_counter()
        fused = fuse_ranked(words, dense, len(items))
        yield (
            case,
            {
                name: [items[int(h.record_id)]["id"] for h in hits]
                for name, hits in (("words", words), ("dense", dense), ("fused", fused))
            },
            {
                "words": (split - start) * 1000,
                "dense": (end - split) * 1000,
                "fused": (perf_counter() - start) * 1000,
            },
            bool(exhausted),
        )
