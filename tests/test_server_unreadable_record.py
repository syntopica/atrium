"""A stored record the server cannot read is never taken for an absent one."""

import json
import os

import pytest
from initialize_server_data import initialize_server_data
from server_memory import exported, send


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads every file")
def test_an_unreadable_record_is_not_replaced(tmp_path):
    initialize_server_data(tmp_path)
    old, new = exported("conv"), exported("conv", summary="another summary")
    send(tmp_path, [old])
    path = tmp_path / "synthesis" / "records" / f"{old.job_key}.json"
    path.chmod(0o000)

    with pytest.raises(PermissionError):
        send(tmp_path, [new])

    path.chmod(0o600)
    assert json.loads(path.read_text())["output"] == old.record["output"]


def test_a_record_cut_short_is_replaced(tmp_path):
    initialize_server_data(tmp_path)
    record = exported("conv")
    send(tmp_path, [record])
    path = tmp_path / "synthesis" / "records" / f"{record.job_key}.json"
    path.write_text('{"job')

    assert send(tmp_path, [record]) == {record.job_key: "stored"}
