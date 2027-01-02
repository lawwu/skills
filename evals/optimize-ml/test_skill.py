"""The optimize-ml skill around plumb: its header, links, rules, script and Stop hook.

uv run --project plugins/lawwu-skills/skills/optimize-ml/plumb pytest evals/optimize-ml/test_skill.py
"""

import json
import os
import re
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

SKILL = Path(__file__).parents[2] / "plugins/lawwu-skills/skills/optimize-ml"
HEADER = yaml.safe_load((SKILL / "SKILL.md").read_text().split("---\n")[1])


def test_rules_match_ml_rules():
    render = runpy.run_path(str(Path(__file__).with_name("make_rules.py")))["render"]
    assert (SKILL / "references/rules.md").read_text() == render(), (
        "run: uv run evals/optimize-ml/make_rules.py"
    )


def test_header_fits_the_spec():
    assert HEADER["name"] == SKILL.name
    assert 0 < len(HEADER["description"]) <= 1024
    assert "<" not in HEADER["description"]


@pytest.mark.parametrize(
    "page", [SKILL / "SKILL.md", SKILL / "plumb/README.md", *(SKILL / "references").glob("*.md")]
)
def test_links_lead_somewhere(page):
    for link in re.findall(r"\]\(([^)\s]+)\)", page.read_text()):
        if link.startswith("http"):
            continue
        path, _, anchor = link.partition("#")
        target = (page.parent / path) if path else page
        assert target.exists(), link
        if anchor:
            titles = re.findall(r"^#+ (.+)$", target.read_text(), re.MULTILINE)
            slugs = [re.sub(r"[^\w\- ]", "", t.lower()).replace(" ", "-") for t in titles]
            assert anchor in slugs, link


def test_check_ids_in_the_guides_exist():
    checks = json.loads((SKILL / "plumb/src/plumb/ml-rules.json").read_text())["checks"]
    known = {c["id"] for c in checks}
    for page in [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")]:
        assert set(re.findall(r"MLR\d+", page.read_text())) <= known, page.name


def write_data(root):
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"x": rng.normal(size=400), "plan": rng.choice(["a", "b"], 400)})
    df["y"] = rng.integers(0, 2, 400)
    df["leak"] = df["y"]
    df.iloc[:300].to_csv(root / "train.csv", index=False)
    pd.concat([df.iloc[300:], df.iloc[:25]]).to_csv(root / "test.csv", index=False)


def test_measure_finds_copies_and_a_leak(tmp_path):
    write_data(tmp_path)
    script = str(SKILL / "scripts/measure.py")
    out = subprocess.run(
        [sys.executable, script, "train.csv", "test.csv", "y"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "every column: 25 (20.0%)" in out
    assert next(line for line in out.splitlines() if line.startswith("leak|")).endswith("|1.0")


@pytest.mark.skipif(shutil.which("uvx") is None, reason="needs uvx")
@pytest.mark.parametrize("installed_as", ["plugin", "skill"])
def test_the_stop_hook_blocks_only_where_the_gate_is_on(tmp_path, installed_as):
    """Claude Code sets CLAUDE_PLUGIN_ROOT to the plugin's folder, or to a lone skill's own."""
    command = HEADER["hooks"]["Stop"][0]["hooks"][0]["command"]
    root = SKILL.parents[1] if installed_as == "plugin" else SKILL
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path), "CLAUDE_PLUGIN_ROOT": str(root)}

    def stop():
        event = '{"stop_hook_active": false}'
        p = subprocess.run(
            ["sh", "-c", command], input=event, env=env, capture_output=True, text=True, check=False
        )
        assert p.returncode == 0, p.stderr
        return p.stdout

    project = tmp_path / "models/churn"
    project.mkdir(parents=True)
    write_data(project)
    (project / "plumb.toml").write_text(
        '[data]\ntrain = "train.csv"\ntest = "test.csv"\nlabel = "y"\n'
    )
    assert stop() == ""
    subprocess.run([sys.executable, "-m", "plumb", "gate", "on", str(project)], check=True)
    answer = json.loads(stop())
    assert answer["decision"] == "block"
    assert "MLR201" in answer["reason"] and "MLR202" in answer["reason"]
