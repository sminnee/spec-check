---
name: specs
description: Spec-driven development with spec-trace. INVOKE WHEN creating or changing specs, planning test cases, reviewing spec coverage, or fixing a bug that needs a spec clarification. Covers the spec file format, keycode cross-referencing, and the spec-to-test workflow. Applies only in repos that have a specs directory or a [tool.spec-trace] config.
---

# Specs and tests

This repo uses `spec-trace` to check that behavioural specs and tests stay linked.

Specs live in `{{SPECS_DIR}}/`. Each spec point is a markdown bullet ending in a keycode. Each
test cites the keycodes it covers.

## The format, in brief

A spec point — behaviour text first, keycode last:

```markdown
- Results can be filtered to a date range. Both boundaries are inclusive. `[date-filter-range]`
  - When no date range is given, all records are included. `[date-filter-no-range]`
```

A test cross-reference — directly above the test function:

```python
# SPEC: warehouse/querying#date-filter-range
def test_filters_by_date_range() -> None: ...
```

Keycodes are kebab-case and unique within their spec file. Behaviour text is
≤{{MAX_LENGTH}} characters.

## The loop

- Before implementing, read the relevant spec file and its test file together.
- Every new spec point gets a linked test; every new test gets a spec point.
- A bug fix adds a nested clarifying bullet plus a regression test citing it.
- Specs ship in the same commit as their tests.

## Commands

```bash
spec-trace              # lint; exits non-zero on a gate failure
spec-trace --warn       # include advisory coverage gaps
spec-trace --missing    # list untested spec points
spec-trace docs         # the full convention
```

**For anything not covered above, run `spec-trace docs`.** It prints the canonical convention and
always matches the installed version of the tool.
