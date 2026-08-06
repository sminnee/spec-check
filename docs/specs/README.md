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

## Test layers

The suite has two files, and they have different jobs.

- **`tests/test_spec_linked.py`** — the cross-reference surface. One test per spec point, each
  carrying the `SPEC:` comments for the points it covers. A new spec point gets its test here.
- **`tests/test_internals.py`** — behaviour below the level of a spec point: edge cases of the
  bullet unwrapper, the repo-root fallback, comment-token de-duplication, snippet truncation, and
  how `--json` treats the view flags.

**The tests in `test_internals.py` are intentionally unspecified.** They appear in the advisory
`--warn` output, and that count is expected — it is not drift, and the fix is not to invent
keycodes for them. A spec point for each would describe the implementation rather than the
behaviour of the tool, which is what specs are for. The distinction is worth holding: a spec
point is a contract a consumer could observe; an internals test guards a decision inside the
implementation.

Both files are unit tests: they run in-process, touch the filesystem only through `tmp_path`, and
need no network. This repo therefore sets no `test_types`, so every test is labelled `python` by
language. That default is correct only because there is one layer.

### What `test_types` should map to in a consuming repo

`test_types` labels a test by path prefix, and the label appears in the coverage output. The tool
ships the feature without an opinion on the labels, so pick them by **what a failure tells you**,
not by what the test touches:

- `unit` — a failure means the logic under test is wrong. In-process, no network, no database.
- `integration` — a failure means two components disagree, or a real dependency (a database, the
  filesystem, an HTTP service) behaves differently than assumed.
- `e2e` — a failure means the assembled system is broken for a user, exercised through its real
  entry point.

Map the prefix to the shallowest layer that could produce the failure, and use the same label for
the same meaning across every repo you configure. A spec point covered only at `e2e` is a signal:
the behaviour has no cheap test, so a regression there is slow and expensive to find.
