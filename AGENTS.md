<!-- spec-trace:begin (generated; edit above or below, not inside) -->
## Specs and tests (spec-trace)

Behavioural specs live in `docs/specs/`. Each spec point is a markdown bullet ending in a
keycode, and each test cites the keycodes it covers.

```markdown
- Results can be filtered to a date range. Both boundaries are inclusive. `[date-filter-range]`
```

```python
# SPEC: warehouse/querying#date-filter-range
def test_filters_by_date_range() -> None: ...
```

Before implementing, read the relevant spec file and its test file together. Every new spec point
gets a linked test; every new test gets a spec point. A bug fix adds a nested clarifying bullet
plus a regression test citing it. Specs ship in the same commit as their tests.

Run `spec-trace` to check, and `spec-trace docs` for the full convention.
<!-- spec-trace:end -->
