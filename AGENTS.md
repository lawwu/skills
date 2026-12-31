# Agent Instructions

## Skill Structure
```
plugins/lawwu-skills/skills/<skill-name>/SKILL.md
```

## Creating/Updating Skills
ALWAYS use `/skill-creator` — it handles requirements, writing, registration, and validation.

### Alias Policy
- Keep alias skills only for backward compatibility.
- Do **not** list alias/symlink skills in "Available Skills" documentation tables.
- List only canonical skills in public skill inventories.

### Registration Checklist
1. Create `plugins/lawwu-skills/skills/<skill-name>/SKILL.md`
2. Add to `README.md` Available Skills table (alphabetical by canonical skill name; exclude aliases/symlinks)
3. If the repo has a `.claude/settings.json`, add to it: `Skill(lawwu-skills:<skill-name>)`
4. Add a changeset, for a new or changed skill: `npx changeset`, or write `.changeset/<name>.md` as described in `CONTRIBUTING.md`

## Key Conventions
- Frontmatter `---` must be the **first line** of SKILL.md — no comments before it
- `name` field must match the directory name exactly
- `description` includes trigger keywords — this is how agents discover the skill
- Attribution comments go **after** the closing `---`
- Python scripts: always use `uv run <script>`, never `python` or `python3`
- Keep SKILL.md under 500 lines; move reference material to `references/`

## References
- Skill template and optional fields: `README.md`
- Testing and PR workflow: `CONTRIBUTING.md`
- [Agent Skills Spec](https://agentskills.io/specification)
