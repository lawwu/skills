# Setup fixes

Contents: [Versions](#versions) · [uv](#uv) · [ruff](#ruff) · [ty](#ty) · [CI](#ci) ·
[Workflow security](#workflow-security) · [Dependabot](#dependabot) · [Hooks](#hooks) ·
[Other file types](#other-file-types) · [Docs](#docs) · [GitHub settings](#github-settings)

## Versions

The versions in these examples will age. For each tool and action, use the newest release that
is at least 7 days old: `gh api repos/<owner>/<repo>/releases`. A hijacked release is usually
caught within days.

## uv

**From requirements files.** Keep today's versions by passing the old pins as constraints:

```bash
uv init --bare --name <repo>                       # only if there's no pyproject.toml
uv add -r requirements.in -c requirements.txt      # direct dependencies, at the pinned versions
uv add --dev -r requirements-dev.txt -c requirements.txt
```

Without `--name`, uv names the project after the folder, which is wrong in a worktree. If the
old file is a full `pip freeze`, add only the packages the code imports; adding every line turns
indirect dependencies into direct ones. After locking, compare `uv export --no-hashes` with the
old file and explain each difference.

- **Unpinned requirements** (`>=` or no version) have no versions to keep. Lock what resolves
  now, check that nothing is newer than 7 days, and compare the program's output before and
  after. Don't pass `--exclude-newer` on the command line: the cutoff goes into `uv.lock`, and
  a later plain `uv lock --check` fails.
- **Undeclared imports:** compare every third-party import with the declared dependencies.
  Something installed by hand years ago is often missing.
- **Comments** in the old file are lost. Move the useful ones to `pyproject.toml`.

- **From Poetry or `setup.py`:** move the metadata to `[project]` and dev tools to
  `[dependency-groups]`. Carry over entry points, package data and extras, then check that
  `uv build` produces the same files.
- **An app that isn't installed as a package:** set `[tool.uv] package = false`.
- **`requires-python`:** the oldest version that is really used. `uv init` fills in the local
  one, so check the Dockerfile, CI and host.
- **Standalone scripts:** `uv add --script tool.py requests`, then `uv run tool.py`.
- **Everything that called pip or Python:** Dockerfile, Makefile, README, deploy scripts, cron
  jobs, and the prompts and `--allowedTools` of Claude workflows. Search for `pip install`,
  `python3`, `python -m` and `requirements`. Update live docs, and leave dated records alone.
  Delete the old files last.
- **Optional cooldown for local upgrades:** `[tool.uv] exclude-newer = "7 days"`. It also holds
  back security fixes; `exclude-newer-package` makes an exception for one package.

## ruff

```bash
uv add --dev ruff
```

```toml
[tool.ruff]
line-length = 100   # keep the repo's existing length

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101"]   # assert is how pytest tests work
```

- Start from ruff's default rules. If the repo used flake8, isort or others, add the rule
  families that match, so nothing is lost. `UP` and `B` are good next steps, and
  `ASYNC` for async code: it finds blocking calls.
- Let ruff read the Python version from `requires-python` instead of setting `target-version`.
- Give each ignore a comment with the reason. Prefer per-file ignores to global ones.
- Use `ruff check --fix`, review the diff, and use `--unsafe-fixes` only on code with tests.
- **Formatting touches every file.** If the repo isn't already formatted by black or ruff, ask
  before running `ruff format`. Put it in a commit of its own and list that commit's hash in
  `.git-blame-ignore-revs`. Check for open pull requests it would conflict with.

## ty

```bash
uv add --dev ty
```

```toml
[tool.ty.environment]
python-version = "3.11"     # the oldest supported
python-platform = "linux"   # where it runs, so a Mac and CI agree
```

- Run it in the project's environment (`uv run ty check`) so that it can see the dependencies.
- Check with the packages of that same Python version, which is why the lint job below sets
  `UV_PYTHON`. Packages such as numpy ship different versions for each Python, and ty set to 3.11
  reports errors that aren't real when it reads the types of a package installed for 3.15.
- Most early findings are missing stubs, `None` that isn't handled, and wrong annotations. The
  second kind is often a real bug.
- Dozens of findings often share one cause. `spec_from_file_location` returns an optional, for
  example, and `assert spec and spec.loader` clears every finding after it.
- Suppress one line with `# ty: ignore[rule-name]` and a reason. Exclude folders with their own
  environment, such as examples, in `[tool.ty.src]`.
- `--error-on-warning` in CI once the repo is clean.
- Coming from mypy, look for a ty equivalent of each strict setting. Say so if there isn't one.

## CI

```yaml
name: Tests
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    strategy:
      fail-fast: false
      matrix:
        python: ['3.11', '3.15']  # the oldest and newest supported
    env:
      UV_PYTHON: ${{ matrix.python }}
    steps:
      - uses: actions/checkout@v7.0.1
        with:
          persist-credentials: false
      - uses: astral-sh/setup-uv@v10.4.2
      - run: uv sync --locked
      - run: uv run --locked pytest
  lint:
    name: ruff and ty
    runs-on: ubuntu-latest
    timeout-minutes: 10
    env:
      UV_PYTHON: '3.11'  # the same as python-version for ty
    steps:
      - uses: actions/checkout@v7.0.1
        with:
          persist-credentials: false
      - uses: astral-sh/setup-uv@v10.4.2
      - run: uv sync --locked
      - run: uv run --locked ruff check
      - run: uv run --locked ty check
```

- Add steps to the existing workflow and keep its test runner (`unittest` is fine). The file
  above is for a repo that has none.
- `--locked` fails when `uv.lock` doesn't match `pyproject.toml`. A plain `uv sync` quietly
  updates it, so CI tests something nobody committed. `--frozen` installs from the lockfile
  without checking it, so a stale one passes: use it only where `uv lock --check` has run.
- An app that runs on one Python version needs no matrix.
- Turn off caching in jobs that publish or deploy, so a poisoned cache can't reach a release.
- With no tests, add one that runs the main command. Don't write a whole suite unasked.
- In a private repo, Actions minutes cost money: use path filters, and skip the matrix.

## Workflow security

Use the `lock-github-actions` skill.

**Only in repos owned by `lawwu`:** use the shared actions instead of that skill's inline jobs.
Other owners may have their own, so check their repos before copying jobs around.

```yaml
name: actions
on:
  push:
    branches: [main]
  pull_request:
permissions:
  contents: read
jobs:
  lockfile:
    name: Actions lock
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: lawwu/actions/verify-actions-lock@verify-actions-lock/v1.0.0
  zizmor:
    name: zizmor
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: lawwu/actions/zizmor@zizmor/v1.0.0
```

[lawwu/actions](https://github.com/lawwu/actions) also has shared pieces for `npm ci`, PyPI,
Docker, Pages and plugin frontmatter. Check its README before writing one of those by hand.

**Publishing packages:** PyPI and npm both support trusted publishing, where the registry trusts
one workflow in the repo and there is no token to leak. Replace a stored publishing token with
it. The user has to register the workflow on the registry's site first, so ask, and delete the
old token only after a release has worked.

## Dependabot

```yaml
version: 2
updates:
  - package-ecosystem: uv
    directory: /
    schedule:
      interval: weekly
    # A hijacked release is usually pulled within a week. Security fixes don't wait.
    cooldown:
      default-days: 7
    groups:
      uv-patch:
        patterns: ['*']
        update-types: [patch]
      uv:
        patterns: ['*']
        update-types: [major, minor]
```

- Repeat the entry for each ecosystem the audit lists: `github-actions`, `npm`, `docker`,
  `docker-compose` and so on. Use `directories` for several folders.
- `pre-commit` covers the hooks: it updates each `rev` in `.pre-commit-config.yaml`. It doesn't
  read `prek.toml`; update that with `prek update`.
- Ignore major versions that need work by hand, such as a Postgres or Node base image.
- If the repo uses Renovate, keep it and set `minimumReleaseAge` instead.
- **Merging patches automatically (`lawwu` repos).** Copy the caller workflow from "Merge
  Dependabot updates" in the lawwu/actions README. It merges patch groups and security fixes
  once the other checks pass, so offer it only where tests run on pull requests: without
  checks, updates merge untested. A merge made this way doesn't start push workflows, which
  matters if the repo deploys on push.

## Hooks

`.pre-commit-config.yaml`, run by [prek](https://prek.j178.dev) (`prek install`, or
`uvx prek run --all-files`):

```yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: check-merge-conflict
      - id: check-yaml
      - id: check-added-large-files
      - id: detect-private-key
      - id: end-of-file-fixer
      - id: trailing-whitespace
  - repo: local
    hooks:
      - id: ruff-check
        name: ruff check
        entry: uv run --locked ruff check --fix
        language: system
        types_or: [python, pyi]
  - repo: https://github.com/rhysd/actionlint
    rev: v1.7.12
    hooks:
      - id: actionlint
```

- Look for append-only, generated or vendored folders first and `exclude` them: the whitespace
  hooks rewrite files. Put the first run over all files in a commit of its own.
- Keep hooks to a few seconds. ty and tests belong in CI.
- For repos that are mostly writing, consider markdownlint and codespell.
- The local ruff hook uses the version in `uv.lock`. With `ruff-pre-commit`, the version is
  written in two places, and an update to one leaves them disagreeing.
- Run the hooks in CI with `j178/prek-action`, since a local hook can be skipped. Set its
  `prek-version`, or it installs whatever is newest that day. The job needs uv and `uv sync
  --locked` first. It adds an action, so run `gh actions-lock` again afterwards.

## Other file types

Add one only if the repo has those files, and run it once first. If nothing it reports is worth
fixing, leave it out: a check that only produces ignores costs more than it catches.

| Files | Check | Notes |
|---|---|---|
| Dockerfile | `uvx --from hadolint-bin hadolint --failure-threshold warning --ignore DL3008 Dockerfile` | DL3008 wants pinned apt versions, which break when Debian removes them. Also build the image in CI and run it once |
| Shell scripts | `shellcheck -S warning` | It can't read zsh. Quoting built on purpose for a remote shell gets a `# shellcheck disable=` with the reason |
| JavaScript or TypeScript, no linter yet | `npx oxlint` | Needs no config. Keep ESLint or Biome if the repo has one: replacing a working linter is a separate request |
| TypeScript with a lot of async code | `npx -p oxlint -p oxlint-tsgolint oxlint --type-aware` | Finds promises nobody awaits, whose errors can vanish. Works beside ESLint. Install the dependencies first. Turn `no-floating-promises` off for `node:test` files, where `test()` needn't be awaited |
| JavaScript, any | `npx knip --include dependencies,unlisted` | Finds undeclared packages. Its unused files and exports need entry points configured first; anything a server hands to the browser looks unused |
| TypeScript | `npx tsc --noEmit` | Bundlers strip types without checking them, so a build passing proves nothing. Don't add `checkJs` to plain JavaScript just for this: it is a migration |
| Docker Compose | `uvx check-jsonschema --builtin-schema vendor.compose-spec <files>` | Reads no env files and needs no Docker, unlike `docker compose config`, which can print secrets. It also has hooks: `check-compose-spec`, `check-dependabot`, `check-github-workflows` |
| Wrangler config | `uvx --with json5 check-jsonschema --force-filetype json5 --schemafile node_modules/wrangler/config-schema.json wrangler.jsonc` | For `.toml`, use `--with tomli` and no file type. `wrangler deploy --dry-run` in CI also checks the build |
| SQL | Run it: migrations against an empty database, `sqlmesh test`, `dbt parse`, or `bq query --dry_run` | Catches missing columns, which linters can't. Use the right sqlfluff dialect if the team wants a linter, without its layout rules |
| Postgres migrations on large live tables | `npx squawk-cli` | Warns about locks, such as an index built without `CONCURRENTLY`. Mostly noise for small tables |
| Data files | Parse every JSON, JSONL and CSV; check them against a schema if there is one; `PRAGMA quick_check` for SQLite | Worth a CI check only if data is edited by hand or by a job |
| Python dependencies | `uv run --with deptry deptry .` | Finds undeclared and unused packages. Run it in the synced environment, or it reports declared ones such as `yaml` from pyyaml. Exclude examples. If it calls the repo's own package undeclared, add `--known-first-party <package>` |
| `SKILL.md`, agents, commands | `lawwu/actions/validate-frontmatter` | For repos that publish a plugin |

oxfmt, from the same project as oxlint, is a fast formatter that works like Prettier. It is in
beta and, like any formatter, rewrites most files, so follow the rule for `ruff format`: ask
first. Leave the other oxc parts (parser, transformer, resolver, minifier) to the bundler.

Leave generated and vendored files out of every linter: one bundled file can produce more
findings than the rest of the repo. For large data files, the gain is in the format: JSON rows
kept as Parquet are often many times smaller and load faster. Convert only if every reader can
change, and move data that changes often out of git, since each version stays in history.

Tried on these kinds of repos and not worth adding: typos (flags MAPE and variable names),
sqlfluff and swift-format (thousands of layout findings, no bugs), and `uv audit` where
Dependabot alerts are on, since they cover the same advisories.

## Docs

- **`AGENTS.md`:** what an agent can't easily find by looking: the few commands to start with,
  what must never be touched, the reasons behind odd choices, and traps. It is read on every
  task, so leave out what one look at a config file or `--help` would show; copies go stale.
  Check every command by running it.
- **Repeated mistakes:** `git log -E -i --grep='^(revert|fix)' --oneline` and the review
  comments (`gh api --paginate repos/<owner>/<repo>/pulls/comments`) show what keeps going
  wrong. For a mistake made twice, use the strongest fix that is cheap: a design that rules it
  out, then a type, then a lint rule or test. Write it in `AGENTS.md` only if it needs judgment.
  Show that the new check fails on the old mistake. If nothing has repeated, add nothing.
- **`CLAUDE.md`:** remove it. Claude Code reads `AGENTS.md` itself from version 2.1.277 (2.1.281
  with Bedrock or telemetry off). If there's no `AGENTS.md`, `git mv` it. If there are both,
  merge what differs into `AGENTS.md`, show the user any conflicts, then delete it. `@file`
  imports keep working. Do the same in subfolders, and update links and workflows that name it.
  - **Symlinks:** end with one real `AGENTS.md` in each folder and no link between the two names.
    Look first with `git ls-files -s | grep ^120000` and `readlink`, because renaming a link over
    its own target destroys the text.
    - `CLAUDE.md` links to the `AGENTS.md` beside it: `git rm CLAUDE.md`. Do the same for
      a link in a subfolder to the file in a folder above, which already covers it.
    - `AGENTS.md` links to `CLAUDE.md`: `git rm AGENTS.md`, then `git mv CLAUDE.md AGENTS.md`.
    - Either links to any other file: `git rm` the links, then `git mv` that file to `AGENTS.md`.
      If it lies outside the repo or is used elsewhere, ask first. An `AGENTS.md` in another
      folder counts as used elsewhere: it covers only that folder, so the root needs its own.
    - Point other links to the old name, such as `GEMINI.md`, at `AGENTS.md`. Then check that
      `AGENTS.md` is a regular file with the same text as before.
  - By default Claude Code reads `AGENTS.md` only if there's no `CLAUDE.md`, `.claude/CLAUDE.md`
    or `CLAUDE.local.md` in that folder or above, so one leftover file silently turns it off.
    A `CLAUDE.local.md` is personal and untracked: tell the user instead of deleting it.
  - Leave a `CLAUDE.md` that is a sample or template for readers, not instructions for the repo.
  - If people or CI use an older version, keep a `CLAUDE.md` with only `@AGENTS.md` for now.
- **README:** what it is, how to install it, how to run it.
- **`.gitignore`:** `.env`, `.env.*` with an exception for `.env.example`, `.venv/`, caches.
  Hooks that protect secrets may block a command that mentions `.env`, even this harmless one.
  Don't work around it: give the user the lines to add.
- **License:** the owner's choice. Ask.

## GitHub settings

Ask first, and show the current value beside each change. `R` is `<owner>/<repo>`.

```bash
gh repo edit "$R" --delete-branch-on-merge
gh api -X PUT "repos/$R/vulnerability-alerts"
gh api -X PUT "repos/$R/automated-security-fixes"
gh repo edit "$R" --enable-secret-scanning
gh repo edit "$R" --enable-secret-scanning-push-protection
gh api -X PUT "repos/$R/actions/permissions/workflow" -f default_workflow_permissions=read
```

Before making tokens read-only, check that each workflow that writes declares its own
`permissions`. Private repos need a paid plan for secret scanning and rulesets; skip those there.

A ruleset that blocks force pushes and deletion:

```bash
gh api -X POST "repos/$R/rulesets" --input - <<'JSON'
{"name": "main: no force pushes or deletion", "target": "branch", "enforcement": "active",
 "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
 "rules": [{"type": "deletion"}, {"type": "non_fast_forward"}]}
JSON
```

For required checks, read the exact names from a finished run, since a matrix job reports as
`test (3.11)`:

```bash
gh api "repos/$R/commits/<sha>/check-runs" --jq '.check_runs[] | [.name, .app.id] | @tsv'
```

Put them in a second ruleset with a `required_status_checks` rule, using each check's app ID as
its `integration_id`. If one already exists, add to it and leave the rest as it is. Never
require a check that is skipped by a path filter: it stays pending and blocks the merge.
