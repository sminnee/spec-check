# Coding standards

Project-level invariants for spec-trace. These are the rules a reviewer must check, because no
linter can.

## Zero runtime dependencies

`dependencies = []` in `pyproject.toml` stays empty. The tool must run in CI with nothing but
Python 3.11+.

**Reject any change that adds a runtime dependency.** This is the one change that breaks the
distribution story: `uvx spec-trace` and `uv tool install spec-trace` both rely on the package
being stdlib-only. Dev-only tools belong in the `dev` extra, which is not a runtime dependency.

## Templates are package resources, not files on disk

The six templates under `src/spec_trace/templates/` are read with `importlib.resources`
(`read_template` in `init_cmd.py`). Never build a path from `__file__` or from the current working
directory. The package must work from an installed wheel, where the templates may not exist as
plain files.

Template content is written verbatim into other people's repositories, and tests assert against
it. Treat a whitespace change to a template as a behaviour change.

## The hard-fail versus advisory split is deliberate

The gate hard-fails on referential integrity only:

- orphaned refs — a test cites a spec ID that does not exist
- malformed refs — a `SPEC:` token with no `#keycode`
- duplicate IDs — the same keycode twice in one spec file
- over-long bullets — behaviour text above the configured limit

Coverage gaps — untested spec points and unspecified tests — are advisory, shown under `--warn`.

**Do not move a coverage check into the failing set.** The failures above are cheap to fix and
objectively wrong. A gate that failed on coverage would be turned off within a month, and then the
referential checks go with it. `Results.failed` in `checker.py` is where the split is expressed.

## The exit-code contract

- `0` — pass. Includes a clean run and a run with advisory warnings only.
- `1` — a gate failure. `Results.failed` is true.
- `2` — a config error, or no specs directory at the configured path.

Exit `2` for a missing specs directory is load-bearing: exiting `0` would let a misconfigured repo
look like a passing gate.

## Changing what the gate fails on

A new failure condition is not one change. Four surfaces enumerate what the gate fails on, and
they must all move in step:

1. `Results.failed` in `src/spec_trace/checker.py` — the behaviour.
2. The `the gate fails on:` block in the `EPILOG` in `src/spec_trace/cli.py` — what `--help` says.
3. The "What the gate fails on" table in `README.md`.
4. The "What the gate fails on" list in `src/spec_trace/templates/convention.md` — what
   `spec-trace docs` prints, and what ships to consumers.

A review that checks only the first surface passes a change that leaves the other three lying to
the user.

The same applies to a new config setting: `README.md` documents the settings, and
`docs/specs/cli/configuration.md` specs them.

## Specs ship with tests

Every new spec point gets a linked test, and every new test gets a spec point, in the same commit.
A bug fix adds a nested clarifying bullet plus a regression test citing it. See
`.claude/skills/specs/SKILL.md`, or run `spec-trace docs`.

Test fixtures must be built with the `tests/spec_fixtures.py` helpers. A literal `SPEC:` marker or
a literal test-function definition inside a fixture registers as a real reference or a real test,
which is why this repo needs no `exclude_files` entries.
