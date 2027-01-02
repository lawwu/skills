"""Check that the skills' scripts start on every Python they claim to support, and that the README
lists every skill. The vendored skill-creator is left out of the script checks."""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SKILLS = ROOT / "plugins/lawwu-skills/skills"
SCRIPTS = sorted(s for s in SKILLS.glob("*/scripts/*.py") if "skill-creator" not in s.parts)
NEWEST = "3.15"


def run_script(script: Path, python: str, *args: object) -> str:
    command = ["uv", "run", "--no-project", "--python", python, "--script", str(script)]
    done = subprocess.run(
        [*command, *map(str, args)], capture_output=True, text=True, timeout=120, check=False
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def oldest(script: Path) -> str:
    found = re.search(r'^# requires-python = ">=([\d.]+)"$', script.read_text(), re.MULTILINE)
    assert found, f"{script} has no inline requires-python"
    return found[1]


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda s: s.stem)
@pytest.mark.parametrize("version", ["oldest", "newest"])
def test_script_starts(script: Path, version: str):
    python = oldest(script) if version == "oldest" else NEWEST
    assert "usage:" in run_script(script, python, "--help")


def test_audit_reports_the_gaps_of_a_bare_repo(tmp_path: Path):
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    (tmp_path / "app.py").write_text("print('hi')\n")
    (tmp_path / "requirements.txt").write_text("requests\n")
    subprocess.run(["git", "-C", tmp_path, "add", "."], check=True)
    audit = SKILLS / "optimize-repo/scripts/audit_repo.py"
    report = run_script(audit, oldest(audit), "--no-github", tmp_path)
    for rule in ("python-on-uv", "code-is-linted", "types-are-checked"):
        assert f"| GAP | {rule} |" in report


def test_readme_lists_every_skill():
    listed = re.findall(
        r"^\| \[([\w-]+)\]\((.+?/skills/.+?)\) \|", (ROOT / "README.md").read_text(), re.MULTILINE
    )
    # Symlinks are aliases, which AGENTS.md keeps out of the table.
    skills = sorted(s.parent for s in SKILLS.glob("*/SKILL.md") if not s.parent.is_symlink())
    assert listed == [(s.name, f"{s.relative_to(ROOT)}/SKILL.md") for s in skills]
