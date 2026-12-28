from __future__ import annotations

import json

from hubstaff_wrapper import writer_cli
from hubstaff_wrapper.maps import IdMapStore
from tests.conftest import FakeClient

from tests.test_service_reader import _seed


def test_writer_cli_defaults_to_dry_run(monkeypatch, tmp_path, capsys):
    client = FakeClient()
    _seed(client)
    monkeypatch.setattr(writer_cli, "HubstaffService", _service_factory(client))
    code = writer_cli.main(
        [
            "update",
            "Target task",
            "--subject",
            "Renamed",
            "--project",
            "Project A",
            "--map-path",
            str(tmp_path),
        ]
    )
    assert code == 0
    output = json.loads(capsys.readouterr().out)
    assert output["payload"] == {"task": {"subject": "Renamed"}}
    assert client.updated_tasks == []


def test_writer_cli_apply_sends_update(monkeypatch, tmp_path, capsys):
    client = FakeClient()
    _seed(client)
    monkeypatch.setattr(writer_cli, "HubstaffService", _service_factory(client))
    code = writer_cli.main(
        [
            "update",
            "Target task",
            "--subject",
            "Renamed",
            "--project",
            "Project A",
            "--map-path",
            str(tmp_path),
            "--apply",
        ]
    )
    assert code == 0
    output = json.loads(capsys.readouterr().out)
    assert output["task"]["subject"] == "Renamed"
    assert client.updated_tasks[0][0] == 11


def _service_factory(client):
    from hubstaff_wrapper.service import HubstaffService

    real = HubstaffService

    def factory(*args, **kwargs):
        timeout = args[0].timeout if args else kwargs.get("client", client).timeout
        built_client = client
        built_client.timeout = timeout
        return real(built_client, **{k: v for k, v in kwargs.items() if k != "client"})

    return factory
