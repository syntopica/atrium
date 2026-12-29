"""A record of millions of characters must not be tokenized whole to keep 256 tokens."""

import pytest
from test_cap_query_tokens import _tokenizer
from tokenizers.processors import TemplateProcessing

from atrium.rerank.encode_pairs import encode_pairs

_MAX_LEN = 16


class _Recording:
    def __init__(self):
        self.tokenizer = _tokenizer()
        self.tokenizer.post_processor = TemplateProcessing(single="$A", pair="$A $B")
        self.tokenizer.enable_padding()
        self.tokenizer.enable_truncation(max_length=_MAX_LEN, strategy="only_second")
        self.read = []

    def encode_batch(self, pairs):
        self.read.append(max(len(text) for _, text in pairs))
        return self.tokenizer.encode_batch(pairs)


def _ids(encodings):
    return [encoding.ids for encoding in encodings]


def test_a_long_text_is_read_only_as_far_as_the_model_needs():
    recording = _Recording()
    texts = ["a b " * 500_000, "b a"]

    encodings = encode_pairs(recording, "a", texts, _MAX_LEN)

    assert max(recording.read) <= 8192
    assert _ids(encodings) == _ids(recording.tokenizer.encode_batch([("a", t) for t in texts]))


@pytest.mark.parametrize(
    "texts", [["a b"], [" " * 9000 + "b a b"], ["a b " * 100, " " * 9000 + "b"]]
)
def test_a_text_whose_start_does_not_fill_the_model_is_read_whole(texts):
    recording = _Recording()

    encodings = encode_pairs(recording, "a", texts, _MAX_LEN)

    assert _ids(encodings) == _ids(recording.tokenizer.encode_batch([("a", t) for t in texts]))
