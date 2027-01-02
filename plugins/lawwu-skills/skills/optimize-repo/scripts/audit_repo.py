# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Audit a repository's tooling and GitHub settings. Read-only: it changes nothing.

Usage: uv run audit_repo.py [PATH ...] [--no-github]
"""

import argparse
import json
import os
import re
import subprocess
import tomllib
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

import yaml

Row = tuple[str, str, str]  # status, rule id, detail
RULES = Path(__file__).parents[1] / "rules.toml"

LEGACY_PYTHON = ("black", "isort", "flake8", "pylint", "mypy", "pyright")
SKIP_DIRS = {"node_modules", "vendor", "third_party", "fixtures", "testdata", "examples"}
LARGE_BYTES = 5_000_000


def run(cmd: list[str], cwd: Path) -> tuple[int, str]:
    try:
        done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, str(error)
    return done.returncode, done.stdout


def without_comments(text: str) -> str:
    """Comments mention tools and commands ("was mypy", "run `ruff check` locally") that aren't used."""
    return re.sub(r"(^|\s)#.*", "", text, flags=re.MULTILINE)


class NotARepo(Exception):
    pass


class Repo:
    def __init__(self, path: Path):
        code, top = run(["git", "rev-parse", "--show-toplevel"], path)
        if code:
            raise NotARepo(f"{path} is not a git repository")
        self.root = Path(top.strip())
        listed = run(["git", "ls-files", "-z"], self.root)[1].split("\0")
        self.files = [f for f in listed if f and (self.root / f).is_file()]
        staged = run(["git", "ls-files", "-s", "-z"], self.root)[1].split("\0")
        self.links = [f.split("\t", 1)[1] for f in staged if f.startswith("120000 ")]
        self.workflows = {
            f: self.text(f)
            for f in self.files
            if re.fullmatch(r"\.github/workflows/[^/]+\.ya?ml", f)
        }
        self.ci = "\n".join(
            without_comments(re.sub(r"\\\n\s*", " ", body)) for body in self.workflows.values()
        )
        self.hooks = without_comments(
            self.text(".pre-commit-config.yaml") or self.text("prek.toml")
        )

    def text(self, name: str) -> str:
        path = self.root / name
        return path.read_text(errors="replace") if path.is_file() else ""

    def named(self, *patterns: str) -> list[str]:
        return [
            f
            for f in self.files
            if not SKIP_DIRS & set(PurePosixPath(f).parts)
            and any(PurePosixPath(PurePosixPath(f).name).match(p) for p in patterns)
        ]


def parent(name: str) -> str:
    folder = str(PurePosixPath(name).parent)
    return "/" if folder == "." else f"/{folder}"


def declared(node: object, inside: bool = False) -> Iterator[str]:
    """Package names in every dependency list or table of a pyproject.toml."""
    if isinstance(node, dict):
        for key, value in node.items():
            if inside and not isinstance(value, list):
                yield key.lower()  # Poetry: name = "version"
            yield from declared(value, inside or "dependenc" in key)
    elif isinstance(node, list) and inside:
        for item in node:
            if isinstance(item, str) and (name := re.match(r"[\w.-]+", item)):
                yield name[0].lower()


def tools_in_use(configs: dict[str, dict], hooks: list[str]) -> set[str]:
    """Tools that are configured, depended on or run by a hook. Prose about them doesn't count."""
    found: set[str] = set()
    for config in configs.values():
        found |= {*config.get("tool", {}), *declared(config)}
    for text in hooks:
        for value in re.findall(r"\b(?:id|entry)\b[\"']?\s*[:=]\s*(.*)", text):
            found |= set(re.findall(r"\w+", value))
    return found


def python_rows(repo: Repo) -> Iterator[Row]:
    projects = repo.named("pyproject.toml")
    scripts = repo.named("*.py")
    if not projects and not scripts:
        return

    legacy = repo.named(
        "requirements*.txt", "setup.py", "setup.cfg", "Pipfile", "poetry.lock", "environment.y*ml"
    )
    if legacy:
        yield "GAP", "python-on-uv", f"older dependency files: {', '.join(legacy[:6])}"
    locks = {parent(f) for f in repo.named("uv.lock")}
    configs = {}
    for name in projects:
        try:
            configs[name] = tomllib.loads(repo.text(name))
        except tomllib.TOMLDecodeError as error:
            yield "GAP", "python-on-uv", f"{name} doesn't parse: {error}"
    for name, config in configs.items():
        if "project" not in config:
            continue
        # A workspace member's lock sits in a parent directory.
        folder = parent(name)
        locked = any(
            folder == lock or lock == "/" or folder.startswith(lock + "/") for lock in locks
        )
        yield (
            ("OK", "lockfile-committed", f"{name} is locked")
            if locked
            else ("GAP", "lockfile-committed", f"{name} has no uv.lock")
        )
        if "requires-python" not in config["project"]:
            yield "GAP", "python-on-uv", f"{name} has no requires-python"
    if re.search(r"\bpip3? install\b", repo.ci):
        yield "GAP", "python-on-uv", "CI uses pip install"
    # --frozen installs from the lockfile without checking that it matches pyproject.toml.
    checked = re.search(r"\bUV_LOCKED\b|\buv lock\b.*--(check|locked)\b", repo.ci)
    some_locked = re.search(r"\buv (sync|run)\b.*--locked\b", repo.ci)
    loose_sync = re.search(r"\buv sync\b(?!.*--locked\b)", repo.ci)
    frozen = re.search(r"\bUV_FROZEN\b|\buv (sync|run)\b.*--frozen\b", repo.ci)
    if not checked and (loose_sync or (frozen and not some_locked)):
        how = "with --frozen" if frozen else "without --locked"
        yield (
            "GAP",
            "ci-uses-lockfile",
            f"CI runs uv {how}, so a stale lockfile passes; use --locked",
        )

    tools = tools_in_use(
        configs, [without_comments(repo.text(f)) for f in repo.named(".pre-commit-config.yaml")]
    )
    replaced = [t for t in LEGACY_PYTHON if t in tools]
    if replaced:
        yield "GAP", "code-is-linted", f"tools that ruff or ty can replace: {', '.join(replaced)}"

    has_ruff = bool(repo.named("ruff.toml", ".ruff.toml")) or "ruff" in tools
    for rule, tool, present, command in (
        ("code-is-linted", "ruff", has_ruff, r"\bruff (check|format)\b"),
        ("types-are-checked", "ty", "ty" in tools, r"\bty check\b"),
    ):
        # Hooks count as CI when a workflow runs all of them.
        hooked = re.search(rf"\b{tool}\b", repo.hooks) and re.search(r"prek|pre-commit", repo.ci)
        in_ci = bool(re.search(command, repo.ci) or hooked)
        if present and in_ci:
            yield "OK", rule, f"{tool} is configured and runs in CI"
        else:
            state = "is configured, but CI doesn't run it" if present else "is not set up"
            yield "GAP", rule, f"{tool} {state}"

    if not repo.named("test_*.py", "*_test.py"):
        yield "ASK", "tests-run-in-ci", "no Python tests found"
    elif not re.search(r"\b(pytest|unittest|nox|tox)\b", repo.ci):
        yield "GAP", "tests-run-in-ci", "Python tests exist, but CI doesn't run them"
    else:
        yield "OK", "tests-run-in-ci", "CI runs the Python tests"


def node_rows(repo: Repo) -> Iterator[Row]:
    if not repo.named("package.json"):
        return
    if not repo.named("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb"):
        yield "GAP", "lockfile-committed", "package.json without a lockfile"
    if re.search(r"\bnpm (install|i)\b(?! +(-g|--global))", repo.ci):
        yield "GAP", "ci-uses-lockfile", "CI uses npm install; npm ci keeps to the lockfile"


def workflow_rows(repo: Repo) -> Iterator[Row]:
    if not repo.workflows:
        yield "ASK", "tests-run-in-ci", "no workflows"
        return
    locked = ".github/workflows/actions.lock" in repo.files
    yield (
        "OK" if locked else "GAP",
        "actions-are-locked",
        "actions.lock is present" if locked else "no actions.lock",
    )
    tokens = sorted(
        set(re.findall(r"secrets\.(\w*(?:PYPI|TWINE|UV_PUBLISH|NPM_TOKEN|NODE_AUTH)\w*)", repo.ci))
    )
    if tokens:
        detail = f"a workflow uses {', '.join(tokens)}; trusted publishing needs no token"
        yield "ASK", "publishes-without-tokens", detail
    untimed = []
    for f, body in repo.workflows.items():
        try:
            jobs = yaml.safe_load(body)["jobs"]
        except (yaml.YAMLError, KeyError, TypeError):
            continue  # actionlint and zizmor report broken workflows
        if not isinstance(jobs, dict):
            continue
        untimed += [
            f"{f.rsplit('/', 1)[1]}: {name}"
            for name, job in jobs.items()
            if isinstance(job, dict) and "runs-on" in job and "timeout-minutes" not in job
        ]
    if untimed:
        more = f" and {len(untimed) - 5} more" if len(untimed) > 5 else ""
        detail = f"no timeout-minutes for {', '.join(untimed[:5])}{more}"
        yield "ASK", "jobs-have-time-limits", detail
    for rule, label, pattern in (
        ("workflows-are-linted", "zizmor", r"zizmor"),
        ("actions-are-locked", "actions.lock", r"verify-actions-lock|actions-lock --verify"),
    ):
        hooked = label in repo.hooks and re.search(r"prek|pre-commit", repo.ci)
        found = bool(re.search(pattern, repo.ci) or hooked)
        state = "is checked in CI" if found else "is not checked in CI"
        yield "OK" if found else "GAP", rule, f"{label} {state}"


def other_rows(repo: Repo) -> Iterator[Row]:
    """Checks that only apply to repos holding a certain kind of file."""
    checks = repo.ci + repo.hooks
    shell = repo.named("*.sh", "*.bash")
    js = [f for f in repo.named("*.js", "*.mjs", "*.ts", "*.tsx") if ".min." not in f]
    ts = [f for f in repo.named("*.ts", "*.tsx") if not f.endswith(".d.ts")]
    compose = repo.named("compose*.y*ml", "docker-compose*.y*ml")
    wrangler = repo.named("wrangler.toml", "wrangler.json", "wrangler.jsonc")
    skills = repo.named("SKILL.md")
    configs = "\n".join(repo.text(f) for f in repo.named("package.json"))
    for rule, files, pattern, tool, where in (
        (
            "special-files-checked",
            repo.named("Dockerfile", "*.Dockerfile"),
            "hadolint",
            "hadolint",
            checks,
        ),
        ("special-files-checked", shell, "shellcheck", "shellcheck", checks),
        (
            "code-is-linted",
            js,
            "eslint|oxlint|biome|deno lint",
            "a linter such as oxlint",
            checks + configs,
        ),
        (
            "types-are-checked",
            ts,
            r"\btsc\b|typecheck|astro check",
            "type checking (tsc)",
            checks + configs,
        ),
        ("special-files-checked", compose, "compose-spec|compose config", "a schema check", checks),
        (
            "special-files-checked",
            wrangler,
            "wrangler/config-schema|dry-run",
            "a config check",
            checks + configs,
        ),
        ("special-files-checked", skills, "frontmatter", "a frontmatter check", checks),
    ):
        if files and not re.search(pattern, where):
            yield "ASK", rule, f"{len(files)} file(s) such as {files[0]}, without {tool}"


def merge_rows(repo: Repo) -> Iterator[Row]:
    """Flag updates that merge themselves with nothing checking them."""
    merges = [
        f
        for f, body in repo.workflows.items()
        if re.search(r"dependabot\S*merge|gh pr merge", body)
    ]
    others = [f for f in repo.workflows if f not in merges and "pull_request" in repo.workflows[f]]
    if merges and not others:
        yield (
            "GAP",
            "nothing-merges-untested",
            "updates merge themselves, but no workflow checks pull requests",
        )


def ecosystems(repo: Repo) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}

    def add(kind: str, names: list[str]) -> None:
        if names:
            found.setdefault(kind, set()).update(parent(n) for n in names)

    if repo.workflows:
        found["github-actions"] = {"/"}
    # Local hooks have no version of their own to update.
    hooks = [
        f
        for f in repo.named(".pre-commit-config.yaml")
        if re.search(r"\brepo\b[\"']?:\s*[\"']?(https?:|git@|ssh:)", without_comments(repo.text(f)))
    ]
    add("pre-commit", hooks)
    add("uv", repo.named("uv.lock"))
    add("pip", [f for f in repo.named("requirements*.txt") if parent(f) not in found.get("uv", ())])
    add("npm", repo.named("package-lock.json", "pnpm-lock.yaml", "yarn.lock"))
    add("bun", repo.named("bun.lock"))
    add("docker", repo.named("Dockerfile", "*.Dockerfile"))
    add("docker-compose", repo.named("compose.y*ml", "docker-compose*.y*ml"))
    add("cargo", repo.named("Cargo.lock"))
    add("gomod", repo.named("go.mod"))
    add("swift", repo.named("Package.swift"))
    add("terraform", repo.named(".terraform.lock.hcl"))
    return found


def dependabot_rows(repo: Repo) -> Iterator[Row]:
    if repo.named("renovate.json", "renovate.json5", ".renovaterc", ".renovaterc.json"):
        yield "ASK", "every-ecosystem-updated", "uses Renovate; keep one updater, not both"
        return
    needed = ecosystems(repo)
    config = repo.text(".github/dependabot.yml") or repo.text(".github/dependabot.yaml")
    if not config:
        if needed:
            yield (
                "GAP",
                "every-ecosystem-updated",
                f"not set up; this repo has {', '.join(sorted(needed))}",
            )
        return
    try:
        updates = (yaml.safe_load(config) or {}).get("updates") or []
    except yaml.YAMLError as error:
        yield "GAP", "every-ecosystem-updated", f"config doesn't parse: {error}"
        return
    covered = {u.get("package-ecosystem") for u in updates}
    missing = sorted(set(needed) - covered)
    if missing:
        detail = "; ".join(f"{k} in {', '.join(sorted(needed[k])[:4])}" for k in missing)
        yield "GAP", "every-ecosystem-updated", f"not covered: {detail}"
    else:
        yield (
            "OK",
            "every-ecosystem-updated",
            f"covers {', '.join(sorted(needed)) or 'nothing (nothing needed)'}",
        )
    for key, why in (
        ("cooldown", "the default is only 3 days"),
        ("groups", "one PR per package"),
    ):
        without = sorted({str(u.get("package-ecosystem")) for u in updates if key not in u})
        if without:
            rule = "updates-wait-a-week" if key == "cooldown" else "every-ecosystem-updated"
            yield "GAP", rule, f"no {key} for {', '.join(without)} ({why})"


def instruction_rows(repo: Repo) -> Iterator[Row]:
    """Find what stands between the repo and one real AGENTS.md per folder."""
    rule = "one-instructions-file"

    def named(name: str) -> list[str]:
        return [f for f in {*repo.files, *repo.links} if PurePosixPath(f).name == name]

    def target(link: str) -> str:
        """Where a link leads, from the root of the repo. Follows one step, so chains show."""
        return os.path.normpath(os.path.join(os.path.dirname(link), os.readlink(repo.root / link)))

    def home(claude: str) -> str:
        """The AGENTS.md that takes over from this CLAUDE.md."""
        folder = PurePosixPath(claude).parent
        return str((folder.parent if folder.name == ".claude" else folder) / "AGENTS.md")

    def above(file: str, other: str) -> bool:
        """Whether this file sits in a folder above the one the other's instructions cover."""
        return PurePosixPath(file).parent in PurePosixPath(home(other)).parent.parents

    names = ("AGENTS.md", "CLAUDE.md")
    leads_to = {f: target(f) for f in repo.links if (repo.root / f).is_symlink()}
    plain = []
    for f in sorted(named("CLAUDE.md")):
        to, agents = leads_to.get(f), home(f)
        # Linked AGENTS.md and CLAUDE.md files get a row of their own.
        others = sorted(
            k for k, where in leads_to.items() if where == f and PurePosixPath(k).name not in names
        )
        repoint = f", then point {', '.join(others)} at {agents}" if others else ""
        if to and not (repo.root / f).exists():
            yield "GAP", rule, f"{f} is a broken link to {to}: delete it{repoint}"
        elif to and PurePosixPath(to).name in names and above(to, f):
            yield (
                "GAP",
                rule,
                f"{f} is a link to {to}, which covers this folder: delete it{repoint}",
            )
        elif to == agents:
            yield "GAP", rule, f"{f} is a link to {to}: delete the link, don't rename it{repoint}"
        elif to:
            yield "GAP", rule, f"{f} is a link to {to}, whose text belongs in {agents}{repoint}"
        elif leads_to.get(agents) == f:
            detail = f"{agents} is a link to {f}: delete the link, then rename {f} to it"
            yield "GAP", rule, detail + repoint
        elif others:
            yield "GAP", rule, f"move {f} into {agents}{repoint}"
        else:
            plain.append(f)
    if plain:
        more = f" and {len(plain) - 4} more" if len(plain) > 4 else ""
        detail = (
            f"move into AGENTS.md, which Claude Code skips if it's there: {', '.join(plain[:4])}"
        )
        yield "GAP", rule, detail + more
    for f in sorted(named("AGENTS.md")):
        to = leads_to.get(f)
        if to and not (PurePosixPath(to).name == "CLAUDE.md" and home(to) == f):
            yield "GAP", rule, f"{f} is a link to {to}: make it the real file"


def hygiene_rows(repo: Repo) -> Iterator[Row]:
    if not repo.hooks:
        yield "ASK", "hooks-catch-secrets", "no prek/pre-commit config"
    elif "detect-private-key" not in repo.hooks:
        yield "GAP", "hooks-catch-secrets", "no detect-private-key hook"
    else:
        yield "OK", "hooks-catch-secrets", "configured"

    if not repo.named("README*"):
        yield "GAP", "repo-explains-itself", "no README"
    yield from instruction_rows(repo)
    if (repo.root / "CLAUDE.local.md").exists():
        yield (
            "ASK",
            "one-instructions-file",
            "CLAUDE.local.md on this machine stops Claude Code from reading AGENTS.md",
        )
    if "AGENTS.md" not in repo.files:
        yield "ASK", "one-instructions-file", "no AGENTS.md"

    env = [
        f
        for f in repo.files
        if re.fullmatch(r"\.env(\..+)?", PurePosixPath(f).name)
        and not re.search(r"example|sample|template", f)
    ]
    if env:
        yield (
            "GAP",
            "env-files-stay-out",
            f"env files are committed: {', '.join(env)} (don't print them)",
        )
    if run(["git", "check-ignore", "-q", "--no-index", ".env"], repo.root)[0]:
        yield "GAP", "env-files-stay-out", ".gitignore doesn't cover .env"
    large = [f for f in repo.files if (repo.root / f).stat().st_size > LARGE_BYTES]
    if large:
        yield (
            "ASK",
            "large-files-stay-out",
            f"{len(large)} committed files over 5 MB, such as {large[0]}",
        )


def github_rows(repo: Repo) -> Iterator[Row]:
    code, out = run(["gh", "repo", "view", "--json", "nameWithOwner"], repo.root)
    if code:
        yield (
            "ASK",
            "",
            "couldn't read the GitHub repository (no remote, or gh isn't signed in)",
        )
        return
    base = f"repos/{json.loads(out)['nameWithOwner']}"
    info = json.loads(run(["gh", "api", base], repo.root)[1] or "{}")
    branch = info.get("default_branch", "main")
    calls = (
        f"{base}/rules/branches/{branch}",
        f"{base}/actions/permissions/workflow",
        f"{base}/vulnerability-alerts",
    )
    with ThreadPoolExecutor() as pool:
        rules, token, alerts = pool.map(lambda c: run(["gh", "api", c], repo.root), calls)

    public = info.get("visibility") == "public"
    security = info.get("security_and_analysis") or {}
    yield (
        "INFO",
        "",
        f"{info.get('full_name')} is {info.get('visibility')}, default branch {branch}",
    )
    if public and not info.get("license"):
        yield "ASK", "repo-explains-itself", "public, with no license GitHub recognizes"
    if not info.get("description"):
        yield "GAP", "repo-explains-itself", "no description"
    if not info.get("delete_branch_on_merge"):
        yield "GAP", "merged-branches-deleted", "merged branches aren't deleted"
    if alerts[0]:
        yield (
            "GAP",
            "security-alerts-on",
            "Dependabot alerts look off (or this login can't read them)",
        )
    for key in (
        "dependabot_security_updates",
        "secret_scanning",
        "secret_scanning_push_protection",
    ):
        if security.get(key, {}).get("status") == "disabled":
            yield "GAP", "security-alerts-on", f"{key.replace('_', ' ')} is off"
    if token[0] == 0 and json.loads(token[1]).get("default_workflow_permissions") == "write":
        yield "GAP", "tokens-are-read-only", "workflow tokens can write by default"
    if rules[0]:
        yield (
            "INFO",
            "main-is-protected",
            f"branch rules unavailable (private repos need a paid plan): {branch}",
        )
        return
    active = json.loads(rules[1])
    kinds = {r["type"] for r in active}
    checks = [
        c["context"]
        for r in active
        if r["type"] == "required_status_checks"
        for c in r["parameters"]["required_status_checks"]
    ]
    if checks:
        yield "OK", "main-is-protected", f"required checks: {', '.join(checks)}"
    else:
        yield (
            "GAP",
            "main-is-protected",
            f"no ruleset requires checks on {branch} (classic protection isn't read)",
        )
    if not {"non_fast_forward", "deletion"} <= kinds:
        yield (
            "GAP",
            "main-is-protected",
            f"no ruleset blocks force pushes to and deletion of {branch}",
        )


def read_skips(repo: Repo, known: set[str]) -> tuple[dict[str, str], list[Row]]:
    """The rules this repo opts out of, and what is wrong with its list."""
    name = ".optimize-repo.toml"
    try:
        skips = tomllib.loads(repo.text(name)).get("skip", {})
    except tomllib.TOMLDecodeError as error:
        return {}, [("GAP", "", f"{name} doesn't parse, so nothing is skipped: {error}")]
    if not isinstance(skips, dict):
        return {}, [("GAP", "", f"{name}: skip must be a table of rule = reason")]
    unknown = sorted(set(skips) - known)
    problems = [("GAP", "", f"{name} skips a rule that doesn't exist: {rule}") for rule in unknown]
    return {rule: str(reason) for rule, reason in skips.items() if rule in known}, problems


def audit(path: Path, github: bool) -> str:
    try:
        repo = Repo(path)
    except NotARepo as error:
        return f"# {path}\n\n{error}"
    sections = [
        python_rows,
        node_rows,
        workflow_rows,
        dependabot_rows,
        merge_rows,
        other_rows,
        hygiene_rows,
    ]
    if github:
        sections.append(github_rows)
    rows = [row for section in sections for row in section(repo)]
    known = {rule["id"] for rule in tomllib.loads(RULES.read_text())["rule"]}
    if missing := {rule for _, rule, _ in rows if rule} - known:
        raise SystemExit(f"bug: not in rules.toml: {', '.join(sorted(missing))}")
    skips, problems = read_skips(repo, known)
    rows += problems
    rows = [row for row in rows if row[1] not in skips]
    rows += [("SKIP", rule, reason) for rule, reason in skips.items()]
    order = {"GAP": 0, "ASK": 1, "INFO": 2, "SKIP": 3, "OK": 4}
    rows.sort(key=lambda row: order[row[0]])
    lines = [f"# {repo.root.name}", "", "| Status | Rule | Finding |", "|---|---|---|"]
    lines += [f"| {s} | {a} | {d.replace('|', '/')} |" for s, a, d in rows]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path, default=[Path(".")])
    parser.add_argument("--no-github", action="store_true", help="skip the GitHub settings")
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=6) as pool:
        print("\n\n".join(pool.map(lambda p: audit(p, not args.no_github), args.paths)))


if __name__ == "__main__":
    main()
