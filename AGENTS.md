# Agent Instructions

## Plugins

This repository is one marketplace (`.claude-plugin/marketplace.json`) of four plugins:

| Plugin | Folder | For |
|---|---|---|
| `lawwu-skills` | `plugins/lawwu-skills/` | General skills |
| `agentic-ml` | `plugins/agentic-ml/` | The ML lifecycle, from framing to deployment readiness |
| `data-analyst` | `plugins/data-analyst/` | Analysis: SQL, metrics, experiments, checking and reporting |
| `data-engineering` | `plugins/data-engineering/` | Pipelines, warehouses and their cost |

`agentic-ml`, `data-analyst` and `data-engineering` each have their own `AGENTS.md` with that plugin's design rules. Read it before changing a skill there; it adds to this file.

## Skill Structure
```
plugins/<plugin>/skills/<skill-name>/SKILL.md
```

Put a skill in the plugin whose user would look for it. A skill that fits none of the three specialist plugins goes in `lawwu-skills`.

## Creating/Updating Skills
ALWAYS use `/skill-creator` — it handles requirements, writing, registration, and validation.

### Alias Policy
- Keep alias skills only for backward compatibility.
- Do **not** list alias/symlink skills in "Available Skills" documentation tables.
- List only canonical skills in public skill inventories.

### Registration Checklist
1. Create `plugins/<plugin>/skills/<skill-name>/SKILL.md`
2. Add to the Available Skills table for that plugin: the root `README.md` for `lawwu-skills`, and `plugins/<plugin>/README.md` for the others (alphabetical by canonical skill name unless the table is ordered by stage; exclude aliases/symlinks)
3. If the repo has a `.claude/settings.json`, add to it: `Skill(<plugin>:<skill-name>)`
4. Add a changeset, for a new or changed skill: `npx changeset`, or write `.changeset/<name>.md` as described in `CONTRIBUTING.md`
5. A new plugin also needs `plugins/<plugin>/.claude-plugin/plugin.json`, a `package.json` beside that folder with the same name and version, an entry in `.claude-plugin/marketplace.json`, and a row in the root `README.md` Plugins table

## Key Conventions
- Frontmatter `---` must be the **first line** of SKILL.md — no comments before it
- `name` field must match the directory name exactly
- `description` includes trigger keywords — this is how agents discover the skill
- Attribution comments go **after** the closing `---`
- Python scripts: always use `uv run <script>`, never `python` or `python3`
- Skills that reach for a team's warehouse, catalog, experiment tracker, knowledge base or review surface name the **role**, and a binding under `docs/agents/` in the user's repository says which system fills it (`plugins/agentic-ml/references/systems.md`, `plugins/data-analyst/references/systems.md`). The three shared roles use the same binding files in both plugins; keep their operation lists in step
- Keep SKILL.md under 500 lines; move reference material to `references/`

## References
- Skill template and optional fields: `README.md`
- Testing and PR workflow: `CONTRIBUTING.md`
- [Agent Skills Spec](https://agentskills.io/specification)
