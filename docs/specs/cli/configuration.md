# cli/configuration

> Reads settings from TOML, so the tool works in any repo without code changes.

## Where config comes from

Config is optional. The built-in defaults cover a Python or TypeScript repo that keeps specs in
`docs/specs`, so a new repo needs no config file at all.

- With no config file, built-in defaults apply. `[config-defaults]`
- `[tool.spec-trace]` in `pyproject.toml` is read as config. `[config-pyproject]`
- A `spec-trace.toml` file is read as config. `[config-standalone]`
- `spec-trace.toml` takes precedence over `pyproject.toml`. `[config-precedence]`
- `spec-trace.toml` may nest settings under `[tool.spec-trace]` or omit it. `[config-flat-or-nested]`
- A `pyproject.toml` with no `[tool.spec-trace]` table yields defaults. `[config-absent-table]`

## Settings

- `specs_dir` sets where spec files are read from. `[setting-specs-dir]`
- `max_behaviour_length` sets the bullet length limit. `[setting-max-length]`
- `exclude_dirs` sets which directories are not searched. `[setting-exclude-dirs]`
- `exclude_files` globs match the repo-relative path, not the file name. `[setting-exclude-files]`
- `test_types` maps a path prefix to a test type label. `[setting-test-types]`
- The longest matching `test_types` prefix wins. `[setting-test-types-longest]`

## Languages

A language entry says how to find test files, what a comment looks like, and how to recognise a
test function. Python and TypeScript are built in; another language is a short config entry.

- Python and TypeScript are configured by default. `[language-builtins]`
- A configured language replaces the built-in set. `[language-override]`
- `test_glob` accepts one pattern or a list of patterns. `[language-glob-list]`

## Reporting bad config

Config errors are reported instead of being silently ignored, because a typo that disables a
check is worse than a failure that explains itself.

- Malformed TOML is reported as an error. `[error-bad-toml]`
- A non-positive `max_behaviour_length` is reported as an error. `[error-bad-max-length]`
- A `test_function` that is not valid regex is reported as an error. `[error-bad-regex]`
- A `test_function` with no capture group is reported as an error. `[error-no-capture-group]`
- A config error exits with a usage code, not a gate failure. `[error-exit-code]`

## Finding the repo root

- The repo root is found by walking up for a config file or `.git`. `[root-discovery]`
- `--root` overrides root discovery. `[root-override]`
