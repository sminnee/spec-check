# cli/output

> Renders results for a person, for an agent, and for a machine.

## The default view

The default view is quiet when there is nothing wrong, so a passing gate adds no noise to a CI
log.

- A clean run prints `OK`. `[default-ok]`
- A failing run prints an `ERROR` section for each kind of failure. `[default-error-sections]`
- Every `ERROR` section states how to fix the problem. `[default-states-fix]`
- A failing run ends with a `FAIL` line naming the counts. `[default-fail-line]`
- The `FAIL` line points at `spec-trace docs`. `[default-points-at-docs]`
- Advisory findings alone still print `OK`. `[default-warnings-quiet]`

## Warnings

- `--warn` prints advisory sections and a summary. `[warn-sections]`
- `--warn-unspecified` lists each unspecified test. `[warn-unspecified-detail]`
- Warnings never change the exit code. `[warn-never-fails]`

## Coverage views

- `--ok` lists spec points that have a test. `[view-ok]`
- `--missing` lists spec points that have no test. `[view-missing]`
- `--orphan` lists orphaned references. `[view-orphan]`
  - `--orphan` also lists malformed references. `[view-orphan-malformed]`

## Machine-readable output

- `--json` prints the full result set as JSON. `[json-full-results]`
- The JSON summary reports whether the gate failed. `[json-summary-failed]`
- The JSON coverage map reports tested and total counts per spec file. `[json-coverage]`

## Teaching the format

The error output is the only channel that reaches every agent, including one with no repo
instructions. `--help` is the next: it is what an agent reads when it meets an unfamiliar
command.

- `--help` shows the spec point and `SPEC:` comment formats. `[help-shows-format]`
- `--help` says what the gate fails on. `[help-states-gate]`
- `spec-trace docs` prints the full convention. `[docs-prints-convention]`
- The convention ships inside the package, so it matches the tool. `[docs-versioned-with-tool]`
