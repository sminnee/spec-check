# The spec-trace convention

Specs and tests are two sides of the same coin. This document is the canonical convention: the
spec file format, the test cross-reference format, and the workflow that keeps them together.

`spec-trace docs` prints this file. It ships inside the package, so it always matches the
installed version of the tool.

## What specs are

Specs describe **what the system does** — they are statements of fact about implemented
functionality. If the system does not match the spec, that is a bug to fix.

Specs are written in plain language that makes sense to developers and business analysts
reviewing the system. They read like a concise reference document, not a task list or a code
catalogue.

## Spec file format

````markdown
# warehouse/querying

> Provides the query interface for retrieving aggregated metrics, browsing
> individual records, and exploring dimension values from the warehouse.

## Querying metrics

A metric query specifies a dataset, one or more measures with aggregation
methods, and optional breakdowns and filters.

- A query specifies a dataset and one or more measures. `[metric-query-structure]`
- Multiple measures can be requested in a single query. `[metric-multiple-measures]`
- Zero-value breakdown results are omitted, except for count measures. `[metric-omit-zeros]`

## Date handling

Dates are stored as UTC. When a user gives a date range, the boundaries are read in the
organisation's timezone before they are compared against the stored UTC values.

- Results can be filtered to a date range. Both boundaries are inclusive. `[date-filter-range]`
  - Date boundaries convert from the org timezone to UTC before comparison. `[date-filter-timezone]`
  - When no date range is given, all records are included. `[date-filter-no-range]`
- Results can be broken down by day, week, month, quarter or year. `[date-breakdown-granularity]`
````

### Rules

- **Title**: the subsystem path (for example `warehouse/querying`), not a feature name.
- **Blockquote**: a 1–2 sentence contract preamble — what the component is responsible for.
- **Sections**: group related behaviours. Prose paragraphs between bullets are encouraged.
- **Spec points**: one spec point per bullet (`- `). The behaviour text comes first and the
  keycode last, as `` `[id]` `` — a kebab-case ID in square brackets, in backticks. The keycode
  must be the last token on the bullet.
- **Nested items**: a 2-space-indented child bullet refines the bullet above it, with its own
  keycode.
- **No checkboxes**: everything in the spec is implemented. If it is not, it is a bug.
- **No file paths, no test names**: the keycode is the only cross-reference to tests.
- **Mermaid diagrams**: encouraged where they make data flow or relationships clearer.

### Writing style

- Plain language, not code-speak. "Users can filter results by date range", not "Accepts
  from_date/to_date params in MetricQuery".
- Present tense, declarative. "The reader aggregates…", not "The reader should aggregate…".
- Use context paragraphs to explain *why* something works the way it does, especially for
  non-obvious decisions and edge cases that have caused bugs.
- Be specific about boundary conditions — this is where bugs live.
- **Keep bullets short (enforced)**: each behaviour must be **≤100 characters**, measured on the
  behaviour text alone. The keycode and the list marker do not count. `spec-trace` fails when a
  bullet is too long. If it does not fit, split it into two spec points rather than packing more
  detail into one. A long bullet means the spec point does too much.

### What to include

**Include**: behavioural contracts visible to consumers of the component, edge cases that have
caused bugs, validation rules, security-relevant behaviour, and boundary conditions (empty data,
nulls, zero results).

**Exclude**: implementation details (which SQL functions are used, internal variable names), file
paths, class names, test method names, and performance characteristics unless they are
contractual.

**Granularity**: one spec point per independently testable behaviour. If two things always change
together and are always tested together, they are one spec point. If they can break
independently, they are separate.

## Test ID convention

Each spec point carries a keycode: `{group}-{specific}`, kebab-case, 2–4 segments, **unique
within the spec file**.

The spec file path gives the component context, so keycodes do not repeat the component name.
Tests cite IDs as `file#id`, so the same ID in two different spec files is fine. Only a reuse
*within one file* is a duplicate, and `spec-trace` fails on it.

## Test cross-referencing

Tests cite spec points with a `SPEC:` comment directly above the test function. Uppercase
`SPEC:` keeps it reliable for static analysis.

```python
class WarehouseReaderTest(TestCase):
    # SPEC: warehouse/querying#metric-query-structure
    async def test_basic_metric_aggregation(self) -> None: ...

    # SPEC: warehouse/querying#metric-query-structure
    # SPEC: warehouse/querying#date-filter-range
    async def test_sum_with_date_range(self) -> None: ...
```

```typescript
// SPEC: warehouse/querying#browse-record-fields
test('dataset list view shows sortable records', async () => { ... });
```

Format: `SPEC: {spec-file-path}#{test-id}`. Several refs may stack, one per line, when a test
covers more than one spec point.

## The workflow

The checker is a lint over a convention. The convention only works if specs are written *with*
the code, not patched in after a gate failure.

- **Plan specs first.** Before you implement, read the relevant spec file and its test file
  together. A change to one almost always needs a change to the other.
- **Every new spec point gets a linked test.** No test means an identified gap.
- **Every new test gets a spec point.** No spec point means the spec needs updating.
- **Bug fixes** produce two things: a nested clarifying bullet under the spec point being
  refined, and a regression test that cites it. The bullet says what should happen; the test
  proves it does.
- **Specs ship in the same commit** as the tests that cover them.

This project's own test doctrine — layers, mocking strategy, assertion style, fixtures — is not
part of this convention. Record it separately and link it from your agent instructions.

## Organisation

Specs live under `docs/specs/` by default (`specs_dir` in config). Organise by subsystem, and
split files by what the system *does*, not by code module:

```
docs/specs/
  README.md                    # Landing page: what the app is
  warehouse/
    data-model.md              # Entities, fields, relationships
    ingestion.md               # Schema management, data writing
    querying.md                # Queries, filters, caching
  _cross-cutting/
    date-handling.md           # Contracts spanning subsystems
```

Aim for 50–200 lines per spec file. Treat that as guidance, not a rule: a dense subsystem may
justify more. Split a file when it covers several concerns, and merge it when it is very small.

Type definitions belong inline in the behavioural spec that uses them, not in a separate types
file.

## What the gate fails on

`spec-trace` hard-fails on referential integrity only:

- **Orphaned refs** — a test cites a spec ID that does not exist.
- **Malformed refs** — a `SPEC:` token with no `#keycode`, so it names nothing.
- **Duplicate IDs** — the same keycode twice in one spec file.
- **Over-long bullets** — behaviour text above the configured limit.

These are cheap to fix and objectively wrong. Coverage gaps — untested spec points and
unspecified tests — are advisory warnings shown under `--warn`. This split is deliberate: a gate
that failed on coverage would be deleted within a month.

It checks linkage, not truth. Nothing verifies that a test really exercises the behaviour its
bullet describes. That is the reviewer's job.
