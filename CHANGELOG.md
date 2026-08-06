# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Two things make this file worth keeping while the package is pre-1.0. `spec-trace` runs as a CI
gate, so a new gate condition turns someone else's green build red on upgrade. And
`init --update` rewrites files inside consumer repositories, so an upgrade can change what those
files say. Both need to be readable before upgrading, not discovered afterwards.

`bin/publish` refuses to release while the `Unreleased` section is empty, and retitles it with the
new version as it tags.

## [Unreleased]

## [0.1.2] - 2026-08-06

### Added

- `init --example` writes the starter spec file, which `init` used to write unconditionally. Like
  the specs README, it is written once and never rewritten by `--update`: the file exists to be
  replaced, so it is yours from the first write.
- `init --skill-only` writes only the Claude Code skill, for a repository that already has its own
  specs and wants the agent instructions without a scaffold.
- `bin/check` runs every gate CI runs and reports all failures rather than stopping at the first.
  CI and `bin/publish` both call it, so the gate commands are defined in one place.
- A dead-code gate (vulture). Ruff and pyright catch only intra-scope deadness, so a module-level
  symbol that nothing references was invisible to both. It runs at `min_confidence = 60` because
  vulture scores an unused function or class at exactly 60%, so any higher value reports nothing
  at all. The gate found and removed an unused `ResolvedRoot` class.
- `spec_trace.__all__` names the public library surface — `analyse`, `Config`, `load_config`,
  `Results`, `format_text`, `format_json` — for code that imports the package rather than running
  the command.
- `CONTRIBUTING.md`, and a gates table in the README covering the 3.11/3.13 test matrix.
- `.env.example`, `.editorconfig` and `.gitattributes`. The editor settings are not cosmetic: the
  templates under `src/spec_trace/templates/` are written verbatim into consumer repositories and
  asserted against in tests, so trimmed whitespace or a CRLF checkout changes what the tool emits.
- `tests/test_internals.py` covers behaviour below the level of a spec point. Its tests are
  intentionally unspecified and appear in the advisory `--warn` output; that count is expected and
  is not drift.
- A real `CLAUDE.md`, plus `docs/review/coding-standards.md` and `.claude/review-guides/python.md`.
  `CLAUDE.md` previously imported only a gitignored file, so a fresh clone briefed an agent with
  nothing.
- Coverage is published by the CI test job (`--cov --cov-report=term-missing`) with no threshold.
  The number is a signal to read, not a gate.
- The README now documents `--root`, `--warn-unspecified` and `--version`, which were implemented
  and specced but missing from the only manual the tool has.

### Changed

- **`init` no longer writes a starter spec file.** Its five keycodes had no tests, so a fresh
  scaffold reported five untested spec points that the user had to explain away. Pass `--example`
  to get it back; the file now says so in its own preamble.
- **`init --update` no longer rewrites `<specs_dir>/README.md`.** `init` prints "describe your app
  in the specs README" and the template carries prompts to fill in, so `--update` was deleting the
  hand-written content the tool had asked for. The README is now written once and then belongs to
  the user, and `init` reports it as `yours` rather than as a file `--update` would rewrite. The
  skill is still rewritten whole and the `AGENTS.md` region is still spliced.
- **A `SPEC:` token with no `#keycode` now fails the gate as a malformed reference.** This is a
  behaviour change for downstream repositories: a repo containing a hash-less `SPEC:` token
  passes on 0.1.1 and fails after upgrading. Such a token was previously dropped in silence, and
  the test below it was then counted as unspecified — so the author believed the test was linked
  while the tool said the opposite in an advisory section. A malformed reference names no spec
  path, so no path filter scopes it away: it is reported however the tool is invoked. Fix one by
  adding the keycode (`# SPEC: checker/gate#gate-malformed-ref`) or deleting the token.
- The CI spec-check job runs `spec-trace --warn`. The exit-code contract is unchanged — coverage
  stays advisory — but a spec point that loses its test no longer leaves the job green and
  printing `OK`.

### Fixed

- The scaffolded specs README named `docs/specs/` inside its directory-structure block even when
  `specs_dir` was configured to something else, so it described a directory that did not exist.

## [0.1.1]

First published release.
