"""Keep a natural question's distinctive term in a passage and hook preview."""

import pytest
from test_prompt_context_hook import _answering

from atrium.context.matched_excerpt import matched_excerpt
from atrium.context.render_evidence import render_evidence
from atrium.retrieve.hit import Hit


@pytest.mark.parametrize(
    "question", ["how is the oriole server deployed?", "¿Cómo se despliega el servidor oríole?"]
)
def test_a_distinctive_word_outranks_the_first_common_substring(question):
    text = (
        "How is the server configured? "
        + "orioles deployed servidor " * 200
        + "oríole "
        + "server " * 200
    )
    excerpt, start, end = matched_excerpt(text, question, 2000)
    assert "oríole" in excerpt
    assert excerpt == text[start:end]


@pytest.mark.parametrize("budget", [800, 3000])
def test_second_cut_keeps_the_same_word(tmp_path, budget):
    text = "how is the server " + "x  \n" * 250 + "oriole " + "server " * 150
    hit = Hit("r", text, 1.0, "words", "c", "s", None, "synthesis")
    item = render_evidence(hit, "how is the oriole server deployed", budget, "history", None)
    answer = _answering(tmp_path, {"index_status": "ready", "evidence": [item]})
    assert "oriole" in answer
