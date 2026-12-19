# Contributing

## Philosophy

This repository favors **incremental change** over perfection. Skills are living documents that improve over time through small, iterative updates.

- **Bias toward action** - Ship small improvements rather than waiting for the perfect solution
- **Self-review is the default** - You know your changes best
- **Iterate freely** - Don't hesitate to refine existing skills

## Prerequisites

Install [prek](https://github.com/getsentry/prek) for pre-commit linting:

```bash
pip install prek
pre-commit install
```

## Local Development

```bash
git clone git@github.com:lawwu/skills.git ~/lawwu-skills
claude plugin marketplace add ~/lawwu-skills
claude plugin install lawwu-skills
```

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

Each plugin's `plugin.json` has a `version` field, and each plugin is versioned on its own
([semantic versioning](https://semver.org/)). Claude Code installs by that number: `claude plugin
update <plugin>@lawwu-skills` reports "already at the latest version" until it changes, so a change
reaches people who have the plugin only when its version is bumped.

Bump the version of every plugin your pull request changes, in that pull request:

| Change | Bump |
|---|---|
| A skill removed or renamed, or a change that breaks how a skill is used | major |
| A new skill, or a new capability in one | minor |
| A fix, a wording change, documentation | patch |

When the bump lands on `main`, the `plugin-release` workflow tags it `<plugin>@v<version>` and
publishes a GitHub release whose notes list the commits that touched that plugin's folder.
`agentic-ml` also keeps a hand-written `CHANGELOG.md`: move its `[Unreleased]` entries under the
new version heading when you bump.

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

4. Add the skill to `.claude/settings.json`:

   ```json
   "Skill(lawwu-skills:skill-name)"
   ```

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
