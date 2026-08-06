# Specifications

This directory holds behavioural specifications. Each spec file describes what a component does —
if the system does not match the spec, that is a bug.

For the spec file format, keycode conventions, and the test cross-referencing guide, run
`spec-trace docs`.

## The application

<!-- Describe what this application is and how it is structured. -->

### Services

<!-- - **Name** (`path/`) — one-sentence responsibility. -->

## Subsystems

<!-- Explain how subsystems map onto the codebase. -->

## Directory structure

Specs are organised by subsystem, split by what the system does:

```
docs/specs/
  README.md                    # This file
  example/
    behaviour.md               # A starter spec file
  _cross-cutting/              # Contracts spanning several subsystems
```

Each spec file corresponds to source and test files across the stack. Keep spec file names
aligned with the test files that cover them.
