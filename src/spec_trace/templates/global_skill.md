---
name: spec-trace
description: Spec-driven development with spec-trace. INVOKE WHEN creating or changing specs, planning test cases, reviewing spec coverage, or fixing a bug that needs a spec clarification. Apply only in repos that have a specs directory (usually docs/specs/) or a [tool.spec-trace] config — stay inert in every other repo.
---

# spec-trace

This repo links behavioural specs to tests: spec points are markdown bullets ending in a
`` `[keycode]` ``, and tests cite them with `SPEC: file#id` comments.

**Run `spec-trace docs` for the convention.** It prints the format, the workflow, and what the
gate fails on, always matching the installed version.

Check the repo with `spec-trace`, or `spec-trace --warn` to include coverage gaps.

If the repo has no specs directory and no `[tool.spec-trace]` config, this skill does not apply.
