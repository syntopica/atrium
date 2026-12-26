"""Audit all commit messages against the same regular expressions as pre-push."""

import os
import subprocess
from pathlib import Path

import pytest

from hooks.private_names.private_patterns import private_patterns


def test_no_private_name_in_commit_messages() -> None:
    if not os.environ.get("SYNTOPICA_PERSONAL_DATA_PATTERNS"):
        pytest.skip("SYNTOPICA_PERSONAL_DATA_PATTERNS is unset")
    expressions = private_patterns()
    # Full object IDs published before the guard, audited against the private list.
    # An amended or newly created commit must always be checked.
    published = {
        "139f55b01bc366950ace8e75b5fc477b2f11e4f9",
        "1b85d37bb0ea14436fb714e7c47ffe55706566cd",
        "1d24e223346f9601154544fb66c4c667d6e32640",
        "2a1d07202d4e765836fe4115abf146fe783670d2",
        "326828286ab6638c39a5d6c41ebfdc04a2d96868",
        "389df8d1c60053da4e267ebc7c0ce66d05314021",
        "4289ad2f7c3ee8e32981a77d5116866dae278648",
        "45076b7d30890e9dc87bbac8a3d493af2435ea99",
        "548209d0053130117692edf7b9a1d7ed0b159324",
        "5f650e889324b7c7488a830aa4e3b29ec832fead",
        "7a1cc1fa2609c5a92d7cf20406f9511c66d4e7fa",
        "83c23ee96cb6ecf87498a8047762a4aa10871c21",
        "90c1c7a13fb4bff8d5cfa82c029cea2137beb260",
        "a09f121e3a4288104826bf3b254bf52822f5f1c0",
        "b1a1923ac66c7e73c4b2bbcb4e0b0967d6548bb0",
        "b2213d29df26e77af66e9fe90e68036da3df5246",
        "b3557a92f7ecd8b091078aa37c0863ad50887de1",
        "b4c978e0b07c2c15adfaf4f63d138f55ff8b9b8a",
        "e762a3f3b2f9b24a3e208ff836fc4e10f1143c3b",
        "eb29e31a625b3128c1445440825c769143d98177",
        "ed304abfe6199835b694150cdb60577b4a55160f",
        "ee9f78551e117faeead0a7d0324ba382cad0138d",
    }
    result = subprocess.run(
        ["git", "log", "--format=%H%x00%B%x00%x00"],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=True,
    )
    offenders = []
    for entry in result.stdout.split("\0\0"):
        if entry.strip():
            sha, body = entry.lstrip().split("\0", 1)
            if sha not in published and any(pattern.search(body) for pattern in expressions):
                offenders.append(sha)
    assert not offenders, "Private names in commit messages: " + ", ".join(offenders)
