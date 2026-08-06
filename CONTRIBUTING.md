# Contributing

## Setup

```bash
git clone https://github.com/sminnee/spec-trace
cd spec-trace
cp .env.example .env           # only if your shell sets UV_ENV_FILE; .env.example says why
uv sync --extra dev --locked
bin/check
```

Python 3.11 or newer. `--locked` is what CI runs, so a stale `uv.lock` fails there — run
`uv lock` if the sync reports one.

## Before you commit

```bash
bin/check                 # every gate CI runs
bin/check --only lint     # one gate by name; --list names them all
```

`bin/check` is the single definition of the gate commands: CI runs one gate per job through it,
and `bin/publish` runs it before releasing. Never add a gate command to CI directly — add it to
`bin/check` and name it in the workflow matrix, or the two drift apart. The README's Development
section has a table of what each gate checks.

One difference between `bin/check` and CI: CI runs the tests on 3.11 and 3.13, and `bin/check`
runs them once on your interpreter. If you are on 3.12, green locally does not guarantee green in
CI.

## The house rule: every test cites a spec point

**This repository gates its own specs.** The `spec-check` job means a pull request fails CI if it
adds a test with no `SPEC:` reference, or a spec bullet whose behaviour text is over 100
characters. This surprises people, so here is the whole loop.

Specs live in `docs/specs/`. A spec point is a markdown bullet ending in a keycode:

```markdown
- A malformed reference is reported however the tool is invoked. `[gate-malformed-ref]`
```

A test cites the keycode in a comment directly above the test function:

```python
# SPEC: checker/gate#gate-malformed-ref
def test_malformed_reference_survives_a_path_filter() -> None: ...
```

The spec path is the file under `docs/specs/` without its extension, so the bullet above lives in
`docs/specs/checker/gate.md`. Keycodes are kebab-case and unique within their file.

### A worked example

Say you are adding a `--quiet` flag that suppresses the `OK` line.

1. **Write the spec point first**, in `docs/specs/cli/output.md`, under a heading that fits:

   ```markdown
   - `--quiet` suppresses the `OK` line on a clean run. `[quiet-suppresses-ok]`
   ```

   Keep the behaviour text under 100 characters — that is the gate's limit, and the reason is that
   a bullet you cannot read at a glance is a bullet nobody reads. Describe the behaviour, not the
   implementation.

2. **Write the test**, citing it:

   ```python
   # SPEC: cli/output#quiet-suppresses-ok
   def test_quiet_suppresses_the_ok_line() -> None: ...
   ```

3. **Implement it**, then run `bin/check --only spec-check`.

Both halves ship in the same commit. A spec point with no test shows up as advisory coverage
drift; a test citing a keycode that does not exist is an orphaned reference and **fails the gate**
— with a fuzzy-match suggestion, because a mistyped keycode is the most common failure.

### Fixing a bug

A bug fix adds a nested clarifying bullet under the spec point it belongs to, plus a regression
test citing it. The nested bullet is what stops the same bug returning: it records the case the
original bullet left ambiguous.

### Tests that carry no keycode

Not everything deserves a spec point. Edge cases below the level of stated behaviour live in
`tests/test_internals.py`, which is deliberately unspecified — a spec point for each would
describe the implementation rather than the behaviour of the tool. These appear in the advisory
`--warn` output and are not drift. One test per spec point lives in `tests/test_spec_linked.py`.

### Writing test fixtures

`tests/spec_fixtures.py` assembles reference-shaped and test-shaped strings from parts, so no
literal marker appears in it. Build new fixtures with those helpers. A literal `SPEC:` marker or a
literal `def test_...` inside a fixture string registers as a real reference or a real test, and
the gate reports it.

Run `spec-trace docs` for the full convention, and read `docs/specs/README.md` before changing a
spec.

## Commits and pull requests

Prefix commits with `feat:`, `fix:`, `refactor:` or `chore:`. Explain why the change is right, not
what the diff already shows.

Add an entry to the `Unreleased` section of `CHANGELOG.md` for anything a user of the tool would
notice — a new flag, a changed gate condition, a change to what `init --update` writes. A new gate
condition especially: it turns someone else's green build red on upgrade, and the changelog is
where they find out why. `bin/publish` refuses to release while `Unreleased` is empty.

## Zero runtime dependencies

`dependencies = []` in `pyproject.toml` stays empty. The tool must run in CI with nothing but
Python 3.11+, which is the whole distribution story. Use the stdlib, and read bundled templates
with `importlib.resources` rather than by building a path from `__file__`, because the package
must work from an installed wheel and from `uvx`. Dev-only tools go in the `dev` extra.
