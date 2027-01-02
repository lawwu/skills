# Contributing

## Philosophy

This repository favors **incremental change** over perfection. Skills are living documents that improve over time through small, iterative updates.

- **Bias toward action** - Ship small improvements rather than waiting for the perfect solution
- **Self-review is the default** - You know your changes best
- **Iterate freely** - Don't hesitate to refine existing skills

## Prerequisites

Install [uv](https://docs.astral.sh/uv/), then the commit hooks, which [prek](https://github.com/j178/prek) runs:

```bash
uv tool install prek
prek install
```

## Local Development

```bash
git clone git@github.com:lawwu/skills.git ~/lawwu-skills
claude plugin marketplace add ~/lawwu-skills
claude plugin install lawwu-skills
```

## Checks

CI runs these on every pull request:

```bash
uvx prek run --all-files            # hooks, including ruff
uv run --locked ty check            # types in the skills' scripts
uv run --locked pytest              # each script starts, and the README lists every skill
```

`skill-creator` is vendored, so ruff and ty leave it alone.

## Testing Skills

Before merging, test your changes locally:

1. **Install the plugin from your local clone** (see above)
2. **Restart Claude Code** to pick up changes
3. **Invoke the skill** in a relevant context

   ```bash
   # Explicit invocation
   /skill-name

   # Or describe a task that should trigger the skill
   ```

4. **Verify behavior** - Check that the skill produces the expected guidance and handles edge cases appropriately

## Pull Request Workflow

All changes go through the PR flow, but formal review is optional.

- **Self-review and merge** when you're confident in your change
- **Request review** only when you want a second pair of eyes
- Keep PRs focused - one skill or one improvement per PR when practical

## Versioning

Each plugin has its own version. [Changesets](https://changesets.dev) keeps the versions and each
plugin's `CHANGELOG.md`, as in [mattpocock/skills](https://github.com/mattpocock/skills).

1. A pull request that changes a plugin adds a changeset: run `npx changeset` (after `npm ci`),
   choose the plugins you changed and patch, minor or major for each, and describe the change for
   people who use the skills. CI fails without one. Use `npx changeset --empty` for a change that
   needs no release.
   - **patch:** a fix or better wording
   - **minor:** a new skill, or a skill that does more
   - **major:** a skill removed or renamed
2. After a merge, the `Release` workflow opens or updates a pull request named "Release a new
   version", which collects the waiting changesets. Its checks start when you select **Approve
   workflows to run**.
3. Merging that pull request tags each new version as `<plugin>@<version>` and publishes a GitHub
   release for it.

`claude plugin update` only delivers released versions, so **merged changes reach installed copies
when the release pull request is merged**, not before. Never edit a version by hand.

## GitHub Actions

The workflows' actions are locked to exact commits in `.github/workflows/actions.lock`, and
the `actions` workflow checks the lockfile and lints the workflows on every pull request.

- After adding or changing an action in a workflow, relock with `gh actions-lock`
  (install once with `gh extension install github/gh-actions-lock`).
- Lint the workflows with `uvx zizmor .github/`.
- Keep comments, including `# zizmor: ignore[...]`, off `uses:` lines: relocking rewrites
  those lines and drops trailing comments.
- Dependabot proposes action updates weekly after a 7-day cooldown and updates the lockfile
  in the same pull request. [lawwu/actions](https://github.com/lawwu/actions) checks the
  lockfile and runs zizmor. The merge workflow accepts all-patch groups and linked security
  fixes after other checks pass. Minor and major updates otherwise wait for review.
- Pin the reusable workflow to a full commit SHA. The lockfile covers the composite actions
  but does not pin calls to reusable workflows.

## Adding a New Skill

Pick the plugin first (`lawwu-skills`, `agentic-ml`, `data-analyst` or `data-engineering`) and read its `AGENTS.md` if it has one. The steps below use `lawwu-skills`.

1. Create `plugins/lawwu-skills/skills/<skill-name>/SKILL.md`

2. Add required YAML frontmatter:

   ```yaml
   ---
   name: skill-name
   description: What this skill does. Include trigger keywords.
   ---
   ```

3. Add the skill to the plugin's skills table: the root `README.md` for `lawwu-skills`, `plugins/<plugin>/README.md` for the others

4. If the repo has a `.claude/settings.json`, add the skill to it:

   ```json
   "Skill(lawwu-skills:skill-name)"
   ```

5. Add a changeset (see [Versioning](#versioning))

## Skill Template

Create a new directory under `plugins/lawwu-skills/skills/`:

```
plugins/lawwu-skills/skills/my-skill/
└── SKILL.md
```

**SKILL.md format:**

```yaml
---
name: my-skill
description: A clear description of what this skill does and when to use it. Include keywords that help agents identify when this skill is relevant.
---

# My Skill Name

## Instructions

Step-by-step guidance for the agent.

## Examples

Concrete examples showing expected input/output.

## Guidelines

- Specific rules to follow
- Edge cases to handle
```

### Naming Conventions

- **name**: 1-64 characters, lowercase alphanumeric with hyphens only
- **description**: Up to 1024 characters, include trigger keywords
- Keep SKILL.md under 500 lines; split longer content into reference files

### Optional Fields

| Field | Description |
|-------|-------------|
| `license` | License name or path to license file |
| `compatibility` | Environment requirements (max 500 chars) |
| `allowed-tools` | Comma-separated list of tools the skill can use |
| `metadata` | Arbitrary key-value pairs for additional properties |

```yaml
---
name: my-skill
description: What this skill does
license: MIT
allowed-tools: Read, Grep, Glob
---
```

## Vendoring Skills

When vendoring a skill or agent from an external source, retain proper attribution:

1. **Add a comment** at the top of the file referencing the original source:
   ```markdown
   <!--
   Based on [Original Name] by [Author/Org]:
   https://github.com/example/original-source
   -->
   ```

2. **Include a LICENSE file** in the skill directory if the original has specific licensing requirements.

### Example: code-simplifier

The `code-simplifier` agent is vendored from [Anthropic's official plugins](https://github.com/anthropics/claude-plugins-official). See the attribution comment at the top of the agent file.

## Repository Structure

```
lawwu-skills/
├── .claude-plugin/
│   └── marketplace.json      # Marketplace manifest listing every plugin
├── plugins/
│   ├── lawwu-skills/
│   │   ├── .claude-plugin/plugin.json
│   │   ├── agents/code-simplifier.md
│   │   └── skills/<skill-name>/SKILL.md
│   ├── agentic-ml/           # AGENTS.md, README.md, CHANGELOG.md, references/, scripts/, evals/, demo/
│   │   └── skills/<skill-name>/SKILL.md
│   ├── data-analyst/         # AGENTS.md, README.md, references/
│   │   └── skills/<skill-name>/SKILL.md
│   └── data-engineering/     # AGENTS.md, README.md
│       └── skills/<skill-name>/SKILL.md
├── AGENTS.md                 # Agent-facing documentation
└── README.md
```
