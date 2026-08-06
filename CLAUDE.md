@.claude/CLAUDE.local.md
@AGENTS.md

# spec-trace

A traceability lint between behavioural specs and tests. It reads spec points from markdown
bullets and spec references from test comments, cross-references the two, and fails a build on
broken links.

## Zero runtime dependencies — this is a hard constraint

`dependencies = []` in `pyproject.toml` stays empty. The tool must run in CI with nothing but
Python 3.11+, which is the whole distribution story. Use the stdlib. Read bundled templates with
`importlib.resources`, never by building a filesystem path from `__file__`, because the package
must work from an installed wheel and from `uvx`.

Dev-only tools go in the `dev` extra, which is not a runtime dependency.

## Modules

- **`config`** (`src/spec_trace/config.py`) — reads TOML settings and holds the language
  definitions that make the tool repo-agnostic.
- **`checker`** (`src/spec_trace/checker.py`) — parses spec files and test files, then
  cross-references them.
- **`report`** (`src/spec_trace/report.py`) — renders results as text or JSON.
- **`init_cmd`** (`src/spec_trace/init_cmd.py`) — scaffolds the convention and the agent
  instructions into a repo.
- **`cli`** (`src/spec_trace/cli.py`) — argument parsing and the exit-code contract.

## Gates

```bash
bin/check      # every gate CI runs: format, lint, typecheck, deadcode, test, spec-check
```

Run `bin/check` before you commit. It runs all gates and reports every failure, rather than
stopping at the first. CI runs the same gates as independent jobs.

## Specs

This project uses its own convention. Specs live in `docs/specs/`, and the cross-references live
in `tests/test_spec_linked.py`. Read `docs/specs/README.md` before changing a spec, and invoke the
`specs` skill (`.claude/skills/specs/SKILL.md`) when writing spec points or planning test cases.

`tests/spec_fixtures.py` assembles reference-shaped and test-shaped strings from parts, so no
literal marker appears in it. Build new test fixtures with those helpers. A literal `SPEC:` marker
or a literal `def test_...` inside a fixture registers as a real reference or a real test, and the
gate reports it.

## Review standards

`docs/review/coding-standards.md` holds the project invariants. `.claude/review-guides/python.md`
holds the Python rules the linters cannot express.
