import json

import pytest

from scripts.chatgpt_v4_library import atomic_json, recoverable
from scripts.chatgpt_v4_templates import TEMPLATES


def test_template_tasks(monkeypatch):
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from chatgpt_v4_integrated_cli import validate_request

    assert set(TEMPLATES) == {"防火捲門", "防水閘門", "企業形象", "工程實績"}
    for name, preset in TEMPLATES.items():
        task = validate_request(preset["task"])
        assert task["topic"] == name
        assert preset["shots"]
        with pytest.raises(ValueError):
            validate_request(dict(task, approved=True))


def test_recovery(tmp_path):
    job = tmp_path / "job"
    job.mkdir()
    task = job / "task.json"
    report = job / "integrated-report.json"
    atomic_json(task, {"script": "測試"})
    with pytest.raises(TypeError):
        atomic_json(task, {"bad": object()})
    for status in ("running", "failed"):
        atomic_json(report, {"status": status})
        [(_, name, raw)] = recoverable(tmp_path)
        assert name == "job" and json.loads(raw) == {"script": "測試"}
    atomic_json(report, {"status": "passed"})
    assert not list(recoverable(tmp_path))
    report.write_bytes(b"{")
    assert not list(recoverable(tmp_path))
