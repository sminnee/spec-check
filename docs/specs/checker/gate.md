# checker/gate

> Cross-references spec points against test references, and decides what fails the build.

## What fails

The gate fails only on referential integrity: things that are cheap to fix and objectively
wrong. Coverage gaps are advisory. A gate that failed on coverage would be switched off, and
then nothing would be checked at all.

- A test citing a spec ID that does not exist is an orphaned reference. `[gate-orphaned-ref]`
- A `SPEC:` reference with no `#keycode` fails the gate. `[gate-malformed-ref]`
- The same keycode twice in one spec file is a duplicate. `[gate-duplicate-id]`
- The same keycode in two different spec files is not a duplicate. `[gate-duplicate-scope]`
- An over-long bullet fails the gate. `[gate-over-long]`
- A spec point with no test does not fail the gate. `[gate-untested-advisory]`
- The command exits non-zero when any gate check fails. `[gate-exit-code]`

## Coverage

- A spec point cited by at least one test counts as tested. `[coverage-tested]`
- A spec point cited by no test is untested. `[coverage-untested]`
- Each tested spec point records the kinds of test that cover it. `[coverage-test-types]`
- A test type label can be set by path prefix in config. `[coverage-type-from-config]`

## Filtering by path

A path filter narrows what is reported, not what is parsed. The whole spec set is always read,
so a filtered run finds the same orphaned references as a full run.

- A path filter limits which spec points are reported. `[filter-limits-report]`
- A filtered run still detects orphaned references. `[filter-detects-orphans]`
- A filtered run ignores orphans that point outside the filter. `[filter-scopes-orphans]`
- A malformed reference names no spec path, so no filter scopes it. `[filter-keeps-malformed]`

## Helping the reader fix it

A mistyped keycode is the most common failure, so an orphaned reference names the closest
matching ID when there is one.

- An orphaned reference suggests the closest matching spec ID. `[suggest-close-match]`
- An orphaned reference with no near match makes no suggestion. `[suggest-no-match]`
