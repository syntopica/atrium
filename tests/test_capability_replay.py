"""Adversarial controls for the flat frozen-inventory replay."""

import pytest

from atrium.context.select_evidence import select_evidence
from atrium.retrieve.hit import Hit
from benchmarks.capabilities.alias_order import alias_order
from benchmarks.capabilities.expansion import expansion
from benchmarks.capabilities.grouped import grouped
from benchmarks.capabilities.inventory import inventory
from benchmarks.capabilities.measure import measure
from benchmarks.capabilities.route import route


class TestCapabilityReplay:
    def test_long_first_passage_preserves_short_later_evidence(self):
        long = Hit("long", "routing " * 300, 2.0, "words", "a", "a" * 64, None, "fixture", "user")
        short = Hit("short", "Bay eight", 1.0, "words", "b", "b" * 64, None, "fixture", "assistant")
        response = {
            "query": "routing",
            "limit": 2,
            "max_chars": 24,
            "warnings": [],
            "evidence": [],
            "deduplicated": 0,
        }
        select_evidence([(long, "history", None), (short, "history", None)], response)
        first, second = response["evidence"]
        assert first["truncated"] and second["text"] == short.text
        assert response["text_chars"] <= response["max_chars"]

    def test_refill_never_exceeds_one_page(self):
        keys = list("abcdef")
        documents = {k: {"source": "one" if k in "abcd" else k} for k in keys}
        assert grouped(keys, documents, limit=2, refill=True) == ["a"]
        documents["d"]["source"] = "independent"
        assert grouped(keys, documents, limit=2, refill=True) == ["a", "d"]
        assert grouped(keys, documents, limit=2) == ["a"]
        assert not {"a", "b"} <= set(grouped(keys, documents, limit=2, refill=True))

    def test_alias_collision_and_identifier(self):
        docs = {
            "a": {"text": "bridge", "project": "x"},
            "b": {"text": "bridge comet", "project": "y"},
        }
        assert alias_order("bridge", ["a", "b"], docs) == ["a", "b"]
        assert alias_order("comet", ["a", "b"], docs) == ["b", "a"]
        assert route("ABC_42", {"words": ["a"]}) == "words"
        assert route("ABC_42", {"words": []}) == "dense"

    def test_late_link_and_menu_cost(self):
        keys = list("abcdeihgf")
        documents = {k: {"links": [], "text": k * 60} for k in keys}
        documents["a"]["links"] = list("affghi")
        assert expansion("eager", keys, documents)[0] == list("abcdefgh")
        assert expansion("menu", keys, documents)[0][-1] == "h"
        answers, hint, reads = expansion("pull", keys, documents)
        assert answers[-1] == "i" and reads == 1 and "i" * 48 in hint

    def test_aggregate_cost_and_misses(self):
        class Tokenizer:
            def encode(self, text, *, add_special_tokens):
                self.ids = text.split()
                return self

        docs = {"a": {"links": [], "text": "two tokens", "project": "x", "source": "one"}}
        orders = {k: ["a"] for k in ("words", "dense", "fused")}
        report = dict(
            measure(
                {"query": "needle", "category": "exact", "required": ["a"]},
                orders,
                dict.fromkeys(orders, 3001),
                docs,
                Tokenizer(),
            )
        )
        assert report["fused"]["over_3000ms"] == 1
        assert report["roots"]["tokens"] == 2
        assert report["pull"]["reads"] == 0

    def test_manifest_mismatch_stops_before_reading_sources(self, tmp_path):
        for name in ("questions", "selectors"):
            (tmp_path / f"{name}.json").write_text("[]")
        with pytest.raises(ValueError, match="manifest"):
            inventory(tmp_path)
