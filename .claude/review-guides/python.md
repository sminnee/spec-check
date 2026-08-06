# Python review guide

Rules the linters cannot express. Ruff, pyright and vulture cover the rest — do not report what
they already catch.

## Standard library only

No third-party import in `src/spec_trace/`. Check every new `import` line. `tomllib`, `difflib`,
`fnmatch` and `importlib.resources` are the stdlib answers to the temptations here (TOML parsing,
fuzzy matching, glob matching, package data).

## Typing

- `from __future__ import annotations` at the top of every module.
- Annotate every function signature, including `-> None`. pyright runs in `basic` mode, so it does
  not demand this; a reviewer must.
- Prefer `X | None` over `Optional[X]`, and built-in generics (`list[str]`) over `typing.List`.

## Dataclasses

- Result and config types are `@dataclass(frozen=True)` where they are values that must not be
  mutated after construction — `Config` and `Language` are frozen for this reason.
- A mutable default needs `field(default_factory=...)`. A bare `= []` is a bug, and this is worth
  checking by eye because it is the classic dataclass trap.

## Regexes

- Compile a regex once at module level, or once per run, and pass it down. `parse_test_file` takes
  a prebuilt `spec_ref_re` for exactly this reason — a regex compiled per file is a per-file cost
  in a tree walk.
- Use a raw string for any pattern with a backslash.
- A user-supplied pattern from config must be compiled inside a `try` and re-raised as
  `ConfigError`. A `re.error` reaching the user as a traceback is a bug.

## Errors and exit codes

- Config problems raise `ConfigError`, caught in `cli.main`, and become exit `2` with a message on
  stderr. They never become a traceback.
- Never catch a bare `except:` or `except Exception:` to keep going. Catch the specific error.
- An error message states the fix, not just the problem. Every ERROR section in `report.py` has a
  fix line, because that output is the only channel guaranteed to reach an agent with no skill and
  no repo instructions.

## Paths

- `pathlib.Path` throughout, not `os.path`. The one exception is `os.walk` in
  `checker.find_test_files`, which is used for its in-place `dirnames` pruning — that pruning is
  what makes `exclude_dirs` skip a whole subtree instead of walking it.
- Paths reported to the user are repo-relative. An absolute path in output leaks the developer's
  home directory into CI logs.
- Read and write text with an explicit `encoding="utf-8"`. The platform default is not the same
  everywhere.

## Tests

- One test per behaviour, named for the behaviour, not for the function under test.
- Use `tmp_path` for anything touching the filesystem. No test writes into the repo.
- Assert on the parsed result, not on formatted output, unless the formatting *is* the behaviour
  under test.
- Build fixtures with the `tests/spec_fixtures.py` helpers, never with literal `SPEC:` markers or
  literal test-function definitions. See `docs/review/coding-standards.md`.

## Comments

Comments state a constraint the code cannot show — why a heuristic is loose, why an order matters,
why an exit code is what it is. A comment restating the next line is noise.
