# Run the checks in CI

CI runs plumb straight from this skill's folder in the skills repo, so there is no package to
install and no agent involved. The same input gives the same answer.

```yaml
name: plumb
on: pull_request
permissions:
  contents: read
jobs:
  audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7.0.1
        with:
          persist-credentials: false
      - uses: astral-sh/setup-uv@v10.4.2
      # Get the data and the model here, if they aren't in git.
      - env:
          PLUMB: git+https://github.com/lawwu/skills@<commit>#subdirectory=plugins/lawwu-skills/skills/optimize-ml/plumb
        run: |
          uvx --from "$PLUMB" plumb audit . --out plumb-report
          cat plumb-report/report.md >> "$GITHUB_STEP_SUMMARY"
```

- **Pin `<commit>`** to a full commit SHA of `lawwu/skills`. A branch name would change the checks
  without a change in the project.
- **Say what fails the build** in `plumb.toml`. Start with leakage, and add the rest once they pass:

  ```toml
  [budget]
  audits = { MLR201 = "error", MLR202 = "error", MLR203 = "error", MLR204 = "error" }
  ```

- **The project's own packages:** for a model that needs them, add
  `--with-requirements requirements.txt`, or for boosting libraries
  `--from "plumb[boosting] @ $PLUMB"`.
- **No data in CI?** plumb still checks the code, the tests, the workflows and compiled pipelines. A
  budget that asserts a data check then fails, because the files `plumb.toml` names aren't there. Fetch
  the data or a sample of it first. Or use a second config without `[data]` for CI (`--config`), and
  tell the user that CI no longer checks MLR201, MLR202 or MLR204.
- **Prove it can fail.** On a scratch branch, add a copy of the label to the data as a
  feature, and see the job go red.

If the project locks its actions or pins its uv version, follow its conventions.
