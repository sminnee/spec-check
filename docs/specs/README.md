# spec-trace specifications

This directory holds the behavioural specifications for spec-trace itself. Each spec file
describes what a component does — if the tool does not match the spec, that is a bug.

For the spec file format, keycode conventions, and the test cross-referencing guide, run
`spec-trace docs`.

## The application

spec-trace is a command-line traceability lint. It reads spec points from markdown bullets and
spec references from test comments, cross-references the two, and fails a build on broken links.
It has no runtime dependencies, so it can run in CI with nothing but Python.

### Modules

- **`config`** (`src/spec_trace/config.py`) — reads TOML settings and holds the language
  definitions that make the tool repo-agnostic.
- **`checker`** (`src/spec_trace/checker.py`) — parses spec files and test files, then
  cross-references them.
- **`report`** (`src/spec_trace/report.py`) — renders results as text or JSON.
- **`init_cmd`** (`src/spec_trace/init_cmd.py`) — scaffolds the convention and the agent
  instructions into a repo.
- **`cli`** (`src/spec_trace/cli.py`) — argument parsing and the exit-code contract.

## Subsystems

Specs are split into two subsystems. `checker/` covers reading and cross-referencing, which is
the tool's core behaviour. `cli/` covers everything a user or agent interacts with: config,
output, and scaffolding.

## Directory structure

```
docs/specs/
  README.md                  # This file
  checker/
    parsing.md               # Reading spec files and test files
    gate.md                  # Cross-referencing and what fails the build
  cli/
    configuration.md         # TOML settings and language definitions
    output.md                # Text, JSON, and the agent-facing surfaces
    init.md                  # Scaffolding the convention into a repo
```

Cross-references live in `tests/test_spec_linked.py`. `tests/spec_fixtures.py` assembles every
reference-shaped and test-shaped string from parts, so no literal marker appears in it. That is
deliberate: it keeps `exclude_files` empty here, and every marker the gate finds is a real
cross-reference. A repo that writes such fixtures as literals needs `exclude_files` instead.
