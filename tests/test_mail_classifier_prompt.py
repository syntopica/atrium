"""Recognize complete classifier jobs without filtering a person's question."""

from atrium.ingest.is_machine_prompt import is_machine_prompt
from atrium.synthesize.is_machine_job_episode import is_machine_job_episode


def test_only_the_complete_mail_classifier_opening_marks_an_automated_job() -> None:
    prefix = "You are an email classifier for ExampleMailbox"
    prompt = prefix + ", a personal email intelligence tool.\nReturn a label."
    job = {"role": "user", "text": prompt}
    assert is_machine_prompt("user", prompt)
    assert not is_machine_prompt("assistant", prompt)
    assert not is_machine_prompt("user", prefix + ", can you explain your decision?")
    assert not is_machine_prompt("user", "Please explain: " + prompt)
    assert is_machine_job_episode([0], [job])
    assert not is_machine_job_episode([0, 1], [job, {"role": "user", "text": "Why?"}])
