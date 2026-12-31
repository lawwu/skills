---
name: optimize-repo
description: Optimize a repository in two ways. Setup - audit its tooling and GitHub settings, then fix the gaps - uv, ruff, ty, tests in CI, zizmor and actions.lock, Dependabot with a cooldown, prek hooks, AGENTS.md and GitHub settings. Performance - measure first with Lighthouse, a profiler or a benchmark, rank the possible speedups with their trade-offs, fix the chosen ones and prove each with a before/after measurement. Use whenever someone wants to optimize, modernize, standardize, harden, clean up or audit a repo, add linting, type checking, CI or Dependabot, move from pip, poetry, black, flake8 or mypy to uv, ruff and ty, bring a repo up to the standard of their others, or make an app, site, API, script, test suite or CI faster, even if they name only one of these tools. For only locking GitHub Actions, use lock-github-actions.
---

<!--
The performance section is informed by Lighthouse (https://github.com/GoogleChrome/lighthouse)
and Brendan Gregg's "Performance Prompts"
(https://www.brendangregg.com/blog/2026-12-29/performance-prompts.html). The order for trying
fixes, the questions about a number, the attempt log and proving that checks fail are adapted
from pstack (https://github.com/cursor/plugins/tree/main/pstack), and the advice on short
AGENTS.md files from https://github.com/mattpocock/skills.
-->

# Optimize a repo

Pick the part the request is about:

- **Setup** ("modernize this", "add ruff and ty", "what's missing here?"): the steps below.
- **Performance** ("make this faster", "why is this slow?"): read
  [references/performance.md](references/performance.md) and follow it.
- **Just "optimize this repo"**: do Setup, then finish by naming the one or two things most
  worth measuring. Don't start performance work unasked: it needs a workload and a goal.

Keep the two in separate pull requests. A speedup is hard to review inside a tooling change.

For both: work on a branch, one commit per item, so that any one can be reverted. Run the
existing tests before changing anything, to know what was already broken. Choices the repo
documents win over this skill's defaults. Push or open a pull request only if asked.

## The rules

[rules.toml](rules.toml) holds the rules behind this skill, each with a name, a reason and where
its fix is explained. The audit names the rule for every finding. Use the names in commits, the
pull request and the report, so the user can look one up. Read the rules marked
`judged_by = "agent"` yourself, since the audit can't check them.

If the user decides against a rule for a repo, record it with the reason in
`.optimize-repo.toml` at the repo's root, and later audits will list it as `SKIP`:

```toml
[skip]
types-are-checked = "one-off analysis, not maintained"
```

## 1. Audit

Fetch first, and audit an up-to-date default branch: a stale checkout reports gaps that were
fixed long ago. If the checkout is behind or has uncommitted work, use a new worktree from
`origin/<default branch>` and leave the original alone.

`<skill-dir>` is the folder that holds this file.

```bash
uv run <skill-dir>/scripts/audit_repo.py <repo> [<repo> ...]
```

It only reads, takes several repos at once, and prints one table for each: `GAP` (usually worth
fixing), `ASK` (depends on the repo), `INFO`, `SKIP` and `OK`. `--no-github` skips the GitHub
settings.

It matches text, so check a finding against the files before acting on it. Then read what it
can't judge: `AGENTS.md`, the README's development section, each workflow, and how the code is
run and released.

## 2. Decide what fits

| Repo | What fits |
|---|---|
| Python app or library | Everything below |
| A few Python scripts | Inline dependencies (PEP 723) run with `uv run`, and ruff; ty if they're maintained |
| Node | `npm ci` from a lockfile, its own linter, type checker and tests in CI, Dependabot for `npm` |
| Docs, notes or config | Hooks, Dependabot and workflow checks if it has workflows. No Python tooling |
| Fork, archive or finished experiment | Say so, and suggest archiving it or leaving it alone |

Show the user the gaps you'll fix, the ones you'll skip with the reason, and the settings that
need their approval. If the user named particular tools, do those and offer the rest as a
follow-up; for "optimize this repo", do everything that fits. If they asked for the fixes,
carry on with the file changes. If they only asked what's missing, stop here.

## 3. Fix, in this order

The commands, configs and traps for each item are in
[references/setup.md](references/setup.md); read it before the first fix.

1. **uv**: `pyproject.toml` and a committed `uv.lock` replace requirements files, `setup.py` and
   Poetry. Resolved versions stay the same; upgrades are a separate change.
2. **ruff**: replaces black, isort and flake8. Fix or explain each finding.
3. **ty**: replaces mypy or pyright. Checks against the oldest supported Python; run it once on
   the newest too.
4. **Tests and CI**: every check runs on pull requests, from the lockfile (`--locked`), on the
   oldest and newest supported Python.
5. **Workflow security**: follow the `lock-github-actions` skill for actions.lock and zizmor.
6. **Dependabot**: every ecosystem in the repo, weekly, with a 7-day cooldown, and patches
   grouped apart from minor and major updates.
7. **Hooks**: prek with a small set of fast checks, including `detect-private-key`.
8. **Docs**: one short `AGENTS.md` with what an agent can't easily look up, and no `CLAUDE.md`.
   `.env` ignored, and a license if the repo is public.
9. **Repeated mistakes**: look for them in reverts, fix-up commits and review comments. One that
   has happened twice deserves a check that would have caught it.

Two rules keep this from doing harm:

- **Don't hide findings to get a green check.** Blanket ignores, `|| true` and deleted tests
  leave the repo worse than no linter. If there are too many findings to fix, enable fewer
  rules, say which, and leave the rest as a follow-up.
- **Don't change behavior.** A lint or type fix that alters what the code does is a bug fix:
  make it its own commit and point it out.

If a committed file holds a real secret, stop and tell the user which file, without printing
the value. It has to be revoked; deleting it from the latest commit isn't enough. Rewriting
history needs their approval.

## 4. Verify

Run every command CI will run, from a clean install, and read the output. Run the app or its
main command too: a dependency migration can pass the tests and still break startup. Then rerun
the audit.

Prove that each check you added can fail. In a scratch copy, break one thing on purpose (an
unused import, a wrong type, a failing test, a stale lockfile), run the same command CI runs and
see it fail. A check that passes whatever you do is worse than none, because people trust it.

Report what still fails and whether it failed before you started.

## 5. Pull request

The body has a table of gap, change and result, plus what was skipped and why, and anything CI
can't show before merging, such as a deploy. If the repo is public, include no private repo
names or session links.

## 6. GitHub settings

These take effect at once and aren't in the diff, so list the exact changes and wait for a yes.
The commands are in [references/setup.md](references/setup.md#github-settings).

- Delete branches after merging.
- Dependabot alerts and security updates.
- Secret scanning and push protection. Free on public repos.
- Read-only workflow tokens by default.
- A ruleset that requires the checks, and one that blocks force pushes and deletion. Add the
  required checks only after they have run once on GitHub, or they block every merge.

## Several repos at once

Audit them all in one command, then show one table of repos against gaps and recommend an
order: public repos and ones that deploy or publish come first. Open one pull request per repo.
Finish and merge the first before copying its pattern to the rest.
