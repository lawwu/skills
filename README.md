# lawwu-skills

Agent skills for Claude Code, Codex and other coding agents following the [Agent Skills](https://agentskills.io) open format.

## Plugins

One marketplace, four plugins. Install the ones you want.

| Plugin | Skills | For |
|--------|-------:|-----|
| [lawwu-skills](#lawwu-skills) | 10 | General skills: PR babysitting, GitHub Actions locking, HTML explainers, skill creation |
| [agentic-ml](plugins/agentic-ml/README.md) | 20 | The ML lifecycle: framing, target review, data audits, baselines, training, evaluation, explainability, deployment readiness, with review gates |
| [data-analyst](plugins/data-analyst/README.md) | 10 | Analysis: explore data, write and review SQL, explain metric movements, reconcile numbers, experiments, checking and reporting |
| [data-engineering](plugins/data-engineering/README.md) | 6 | Pipelines and warehouses: failure triage, incremental models, backfills, schema changes, data tests, BigQuery cost |

## Installation

### Claude Code

```bash
claude plugin marketplace add lawwu/skills
claude plugin install lawwu-skills@lawwu-skills
claude plugin install agentic-ml@lawwu-skills
claude plugin install data-analyst@lawwu-skills
claude plugin install data-engineering@lawwu-skills
```

Restart Claude Code after installation. Skills activate automatically when relevant.

**Update:**

```bash
claude plugin marketplace update
claude plugin update lawwu-skills@lawwu-skills
```

Or run `/plugin` to open the plugin manager.

### Skills Package (skills.sh)

For agents supporting the [skills.sh](https://skills.sh) ecosystem:

```bash
npx skills add lawwu/skills
```

## Shared systems

The `agentic-ml` and `data-analyst` skills name a **role** and never a product: the warehouse, the data context layer (what data exists and what is wrong with it), the experiment tracker, the knowledge base (standards, metric definitions, lessons and decisions) and the review surface (where a person comments and signs off). Run `/setup-ml-systems` or `/setup-data-systems` once in a repository and it writes one short file per role under `docs/agents/` saying which system fills it there: BigQuery, Snowflake, PostgreSQL or DuckDB; [Open Data Context Layer](https://github.com/lawwu/open-data-context-layer); MLflow, Weights & Biases or Vertex AI; a Quartz repository; [HTML Server](https://github.com/lawwu/html-server) or pull requests; or a local choice that keeps everything in the repository. Both plugins read the same files.

## lawwu-skills

| Skill | Description |
|-------|-------------|
| [babysit-pr](plugins/lawwu-skills/skills/babysit-pr/SKILL.md) | Shepherd a GitHub pull request to green: resolve conflicts (asking Dependabot to rebase its own PRs), fix failing CI, address review comments, wait for checks, and repeat until it is ready to merge. |
| [costco-price-adjustment](plugins/lawwu-skills/skills/costco-price-adjustment/SKILL.md) | Find Costco purchases whose price has dropped within 30 days, submit the Costco.com price adjustment form for each, and track the credits. |
| [create-skills-marketplace](plugins/lawwu-skills/skills/create-skills-marketplace/SKILL.md) | Scaffold a new Claude Code skills marketplace from the [cookiecutter template](https://github.com/lawwu/skills-marketplace). |
| [data-lessons](plugins/lawwu-skills/skills/data-lessons/SKILL.md) | Turn data corrections into reusable notes tied to tables and columns, then apply them when writing or reviewing SQL. |
| [find-past-work](plugins/lawwu-skills/skills/find-past-work/SKILL.md) | Find work from an earlier Claude Code session and report where it lives now (session, folder, branch, PR or file) and whether it was merged, by searching local transcripts and checking git and GitHub. |
| [hn-blog-review](plugins/lawwu-skills/skills/hn-blog-review/SKILL.md) | Simulate Hacker News comments on a draft blog post to find weak arguments and improve it before publishing. |
| [html-explainer](plugins/lawwu-skills/skills/html-explainer/SKILL.md) | Explain a topic as one self-contained HTML page built around charts, step-through sequence diagrams and clickable diagrams, written for a staff data scientist (personal: tuned to one reader). Adapted from [effective-html](https://github.com/plannotator/effective-html). |
| [lock-github-actions](plugins/lawwu-skills/skills/lock-github-actions/SKILL.md) | Lock a repo's GitHub Actions to exact commits with [gh-actions-lock](https://github.com/github/gh-actions-lock), lint the workflows with [zizmor](https://docs.zizmor.sh) and fix its findings, check both in CI, and make the checks required. |
| [optimize-repo](plugins/lawwu-skills/skills/optimize-repo/SKILL.md) | Optimize a repo's setup or its performance: audit and fix tooling and GitHub settings (uv, ruff, ty, zizmor, Dependabot, hooks, branch rules), or measure, rank and prove speedups with [Lighthouse](https://github.com/GoogleChrome/lighthouse), profilers and benchmarks. |
| [skill-creator](plugins/lawwu-skills/skills/skill-creator/SKILL.md) | Create new skills, modify and improve existing skills, and measure skill performance |

### Subagents

| Subagent | Description |
|----------|-------------|
| [code-simplifier](plugins/lawwu-skills/agents/code-simplifier.md) | Simplifies and refines code for clarity, consistency, and maintainability while preserving all functionality |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup, skill templates, vendoring policy, and the PR workflow.

## Inspiration

- [Sentry's skills marketplace](https://github.com/getsentry/skills)
- [Matt Pocock's skills](https://github.com/mattpocock/skills), for how to write for agents and for the binding pattern
- [nimrodfisher/data-analytics-skills](https://github.com/nimrodfisher/data-analytics-skills) and [Anthropic's data plugin](https://github.com/anthropics/knowledge-work-plugins/tree/main/data), for the data analyst skills
- [Google's data-agent-kit-plugin](https://github.com/GoogleCloudPlatform/data-agent-kit-plugin) and [google/skills](https://github.com/google/skills), for the ML and BigQuery practices
- [effective-html](https://github.com/plannotator/effective-html) and [taste-skill](https://github.com/Leonxlnx/taste-skill), for HTML pages and dashboards
- [claude.yml](https://github.com/anthropics/claude-code-action/blob/f956510b1afc643e768961656c10f7039534d553/examples/claude.yml)
- [validate-frontmatter.yml](https://github.com/anthropics/claude-plugins-official/blob/b36fd4b753018b0b340803579399992a32e43502/.github/workflows/validate-frontmatter.yml)

## References

- [Claude Skills](https://code.claude.com/docs/en/skills)
- [Claude Plugins](https://code.claude.com/docs/en/plugins)
- [Agent Skills Specification](https://agentskills.io/specification)

## License

MIT
