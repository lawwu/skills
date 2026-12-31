from __future__ import annotations

import io
import json

import numpy as np
import pandas as pd
import pytest

from plumb import gate
from plumb.cli import main

TOML = """\
[data]
train = "train.csv"
test = "test.csv"
label = "y"
"""
LEAK = "single-feature-leakage"


@pytest.fixture
def project(tmp_path):
    write_data(tmp_path, leak=True)
    (tmp_path / "plumb.toml").write_text(TOML)
    return tmp_path


def write_data(root, leak):
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"x": rng.normal(size=600), "y": rng.integers(0, 2, 600)})
    df["z"] = df["y"] + rng.normal(0, 0.01, 600) if leak else rng.normal(size=600)
    df[:400].to_csv(root / "train.csv", index=False)
    df[400:].to_csv(root / "test.csv", index=False)


def stop(root, active=False):
    return gate.hook(root, {"stop_hook_active": active})


def test_the_hook_does_nothing_until_the_gate_is_on(project):
    assert stop(project) is None
    assert not (project / ".plumb").exists()


def test_it_blocks_until_the_leak_is_fixed(project):
    assert "open     MLR202" in gate.on(project)
    answer = stop(project)
    assert answer["decision"] == "block" and "MLR202" in answer["reason"]
    write_data(project, leak=False)
    assert stop(project, active=True) is None
    assert "is off" in gate.off(project, None)
    assert stop(project) is None


def test_it_lets_go_after_three_tries_and_tells_the_user(project):
    gate.on(project)
    assert [stop(project, active=i > 0)["decision"] for i in range(3)] == ["block"] * 3
    assert "MLR202" in stop(project, active=True)["systemMessage"]
    assert stop(project)["decision"] == "block"  # a new turn gets its own tries


@pytest.mark.parametrize("extra, why", [
    ('[checks]\nignore = ["MLR202"]', "turned off"),
    ("[budget]\ntolerances = { leakage_score = 1.1 }", "loosened from 0.95 to 1.1"),
])
def test_switching_the_check_off_does_not_close_it(project, extra, why):
    gate.on(project)
    (project / "plumb.toml").write_text(TOML + extra)
    assert why in gate.run(project, gate._read(project))["open"][LEAK]


def test_taking_the_data_away_does_not_close_it(project):
    gate.on(project)
    (project / "plumb.toml").write_text("[data]\n")
    assert "ran when the gate was turned on" in gate.run(project, gate._read(project))["open"][LEAK]
    (project / "plumb.toml").write_text("[data")
    assert "can't be read" in stop(project)["reason"]


def test_turning_it_on_again_does_not_reset_it(project):
    gate.on(project)
    (project / "plumb.toml").write_text(TOML + "[budget]\ntolerances = { leakage_score = 1.1 }")
    assert "loosened" in gate.on(project)


def test_a_waiver_needs_a_reason(project):
    gate.on(project)
    (project / "plumb.toml").write_text(TOML + '[gate]\nwaive = { MLR202 = "ok" }')
    with pytest.raises(ValueError, match="say why"):
        gate.check(project)
    reason = "z is measured at signup, before the outcome."
    (project / "plumb.toml").write_text(TOML + f'[gate]\nwaive = {{ MLR202 = "{reason}" }}')
    passed, text = gate.check(project)
    assert passed and reason in text


def test_off_is_refused_while_a_check_is_open(project, capsys):
    gate.on(project)
    assert main(["gate", "check", str(project)]) == 1
    assert main(["gate", "off", str(project)]) == 2
    assert "still open" in capsys.readouterr().err
    assert main(["gate", "off", str(project), "--reason", "the user stopped here"]) == 0


def test_it_needs_something_to_check(tmp_path):
    with pytest.raises(gate.GateError, match="no leakage check can run"):
        gate.on(tmp_path)


def test_the_hook_command_prints_json(project, monkeypatch, capsys):
    gate.on(project)
    monkeypatch.setattr("sys.stdin", io.StringIO('{"stop_hook_active": false}'))
    assert main(["gate", "hook", str(project)]) == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "block"


def test_every_gated_project_in_a_repo_counts(tmp_path):
    for name in ("a", "models/b"):
        root = tmp_path / name
        root.mkdir(parents=True)
        write_data(root, leak=True)
        (root / "plumb.toml").write_text(TOML)
        gate.on(root)
    reason = (gate.hook_all(tmp_path, {}) or {})["reason"]
    assert "In a: " in reason and "In models/b: " in reason
    write_data(tmp_path / "a", leak=False)
    reason = (gate.hook_all(tmp_path, {}) or {})["reason"]
    assert "In a: " not in reason and "In models/b: " in reason
