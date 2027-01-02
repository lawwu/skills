# lawwu-skills

## 1.2.0

### Minor Changes

- 9be8004: Add `data-lessons`, which turns a correction about a table or column into a reusable note and applies such notes when writing or reviewing SQL.

### Patch Changes

- 068964f: `create-skills-marketplace` gives a hook setup command that works. The skills' scripts now pass ruff and ty, with no change in what they do.

## 1.1.0

### Minor Changes

- 78f3771: Add `optimize-repo`, which audits a repo's setup and speeds up its slow parts. `lock-github-actions` now keeps its `gh` extension install apart from yours.

### Patch Changes

- 30b7f77: `optimize-repo` handles symlinks between `CLAUDE.md` and `AGENTS.md`, and ends with a single real `AGENTS.md`.
