"""A gate on leakage: an agent improving a model can't finish while a leakage check fails.

    plumb gate on       run the leakage checks and turn the gate on
    plumb gate check    run them again; exit status 1 while any is open
    plumb gate off      turn the gate off; refused while any is open, unless --reason says why

``plumb gate hook`` is what the skill's Stop hook runs. It does nothing unless the gate is
on. While a check is open it stops the agent from finishing, up to ``ROUNDS`` times in a
turn. After that it lets the agent stop and tells the user what is still open.

A check is open when it fails, and also when the gate can no longer tell: the check ran when
the gate was turned on and doesn't now, it is listed in ``[checks] ignore``, or its tolerance
was loosened since. The one way past a finding is a written reason in plumb.toml:

    [gate]
    waive = { MLR201 = "Repeat visits look alike once rounded; none is the same visit." }

This catches accidents and shortcuts, not a determined cheat, and only the kinds of leakage
these four checks look for.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from plumb import actions, rubric
from plumb.audits import REGISTRY
from plumb.config import Settings, load
from plumb.gatherers.base import GatherError
from plumb.gatherers.code import CodeGatherer
from plumb.gatherers.data import DataGatherer
from plumb.gatherers.repo import RepoGatherer

CHECKS = ("single-feature-leakage", "preprocessing-before-split", "train-test-overlap",
          "temporal-split")
# What each check allows. A higher value is looser.
TOLERANCES = {"single-feature-leakage": "leakage_score", "train-test-overlap": "overlap_max"}
ROUNDS = 3  # how often one turn can be held back


class GateError(Exception):
    """Something to fix before the gate can be used; shown without a traceback."""


def _state_file(root: Path) -> Path:
    return root / ".plumb" / "gate.json"


def _products(settings: Settings) -> dict[str, Any]:
    """The four checks, with only the gatherers they need."""
    artifacts: dict[str, Any] = {}
    for g in (RepoGatherer(), CodeGatherer(), DataGatherer()):
        try:
            artifacts[g.name] = g.gather(settings, artifacts)
        except Exception as e:
            artifacts[g.name] = GatherError(g.name, f"{type(e).__name__}: {e}")
    return {c: REGISTRY[c].execute(artifacts, settings) for c in CHECKS}


def _name(check: str) -> str:
    return f"{rubric.CODES[check]} {check}"


def run(root: Path, before: dict[str, Any] | None = None) -> dict[str, Any]:
    """Each check as open, waived, passed or not checked, with a line on why."""
    settings = load(root)
    products = _products(settings)
    result: dict[str, Any] = {"open": {}, "waived": {}, "passed": [], "unchecked": {},
                              "tolerances": {t: settings.tol(t) for t in TOLERANCES.values()}}
    for check, p in products.items():
        problem = None
        tol = TOLERANCES.get(check)
        if p.mode == "ignored":
            problem = "turned off in plumb.toml; give a reason under [gate] waive instead"
        elif p.mode == "error":
            problem = f"couldn't run: {p.explanation}"
        elif p.score is None:
            if before and check in before["ran"]:
                problem = f"ran when the gate was turned on, but not now: {p.explanation}"
            else:
                result["unchecked"][check] = p.explanation or "nothing to check"
                continue
        elif p.score < 1:
            problem = f"{p.display or REGISTRY[check].failure_title}. {actions.FIXES[check].do}"
        elif before and tol:
            was, now = before["tolerances"][tol], settings.tol(tol)
            if now > was:
                problem = f"passes only because {tol} was loosened from {was:g} to {now:g}"
        if problem is None:
            result["passed"].append(check)
        elif check in settings.waive:
            result["waived"][check] = settings.waive[check]
        else:
            result["open"][check] = problem
    return result


def describe(result: dict[str, Any]) -> str:
    lines = [f"open     {_name(c)}: {why}" for c, why in result["open"].items()]
    lines += [f"waived   {_name(c)}: {why}" for c, why in result["waived"].items()]
    lines += [f"passed   {_name(c)}" for c in result["passed"]]
    lines += [f"no check {_name(c)}: {why}" for c, why in result["unchecked"].items()]
    return "\n".join(lines)


def _read(root: Path) -> dict[str, Any] | None:
    path = _state_file(root)
    return json.loads(path.read_text()) if path.exists() else None


def _write(root: Path, state: dict[str, Any]) -> None:
    path = _state_file(root)
    path.parent.mkdir(exist_ok=True)
    ignore = path.parent / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n")
    path.write_text(json.dumps(state, indent=2))


def on(root: Path) -> str:
    """Turning it on again keeps what the first time recorded, so it can't be used to reset it."""
    result = run(root, state := _read(root))
    if state is None:
        ran = [c for c in CHECKS if c not in result["unchecked"]]
        if not ran:
            raise GateError("no leakage check can run here. Set [data] train, test and label in "
                            "plumb.toml first")
        state = {"ran": ran, "tolerances": result["tolerances"], "rounds": 0}
        _write(root, state)
    return f"the leakage gate is on\n{describe(result)}"


def check(root: Path) -> tuple[bool, str]:
    result = run(root, _read(root))
    return not result["open"], describe(result)


def off(root: Path, reason: str | None) -> str:
    if _read(root) is None:
        return "the leakage gate was not on"
    passed, text = check(root)
    if not passed and not (reason or "").strip():
        raise GateError(f"still open:\n{text}\nFix it, or pass --reason if the user decided to stop")
    _state_file(root).unlink()
    return f"the leakage gate is off{'' if passed else f', with checks open: {reason}'}\n{text}"


def hook_all(folder: Path, event: dict[str, Any]) -> dict[str, Any] | None:
    """The hook's answer for every gated project in ``folder``, down to two levels below it."""
    found = [f for deep in ("", "*/", "*/*/") for f in sorted(folder.glob(deep + ".plumb/gate.json"))]
    answers = {f.parents[1]: a for f in found if (a := hook(f.parents[1], event))}

    def text(key: str) -> str:
        return "\n\n".join((f"In {root.relative_to(folder)}: " if len(found) > 1 else "") + a[key]
                           for root, a in answers.items() if key in a)

    if reason := text("reason"):
        return {"decision": "block", "reason": reason}
    if message := text("systemMessage"):
        return {"systemMessage": message}
    return None


def hook(root: Path, event: dict[str, Any]) -> dict[str, Any] | None:
    """Claude Code's Stop hook: what to print as JSON, or None to let the agent stop."""
    state = _read(root)
    if state is None:
        return None
    # False on a turn's first try to stop, so each turn has its own rounds.
    rounds = state["rounds"] if event.get("stop_hook_active") else 0
    try:
        still = run(root, state)["open"]
        text = "\n".join(f"- {_name(c)}: {why}" for c, why in still.items())
    except (ValueError, OSError) as e:
        still, text = {"config": str(e)}, f"- plumb.toml can't be read: {e}"
    if not still:
        rounds, answer = 0, None
    elif rounds < ROUNDS:
        rounds += 1
        answer = {"decision": "block", "reason": (
            f"Leakage checks are still open (try {rounds} of {ROUNDS}):\n{text}\n"
            "Fix the data or the code and retrain. If a finding is wrong, or only the user can "
            "settle it, don't work around the check: tell the user which ones are open and "
            "why. Until they are closed, don't report a score as an improvement.")}
    else:
        answer = {"systemMessage": f"Finished with leakage checks still open:\n{text}"}
    _write(root, {**state, "rounds": rounds})
    return answer
