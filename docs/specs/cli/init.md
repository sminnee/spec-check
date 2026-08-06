# cli/init

> Scaffolds the convention into a repo: a place to put specs plus the agent instructions that
> make specs get written with the work instead of after a gate failure.

## What init writes

The convention is the product, and the checker only lints it. `init` therefore installs the
instructions an agent reads while it plans, not only the directory to put specs in.

- `init` creates the specs directory with a landing page. `[init-specs-readme]`
- `init` creates a Claude Code skill in the repo. `[init-skill]`
- `init` adds a section to `AGENTS.md`. `[init-agents-section]`
- The scaffolded specs pass the gate. `[init-scaffold-passes]`
- Templates fill in the configured specs directory. `[init-substitutes-config]`

## Adopting the convention in an existing repo

A repo that adopts the convention needs the instructions more than it needs an example. The
starter spec is opt-in, because no test cites its keycodes: they count as coverage gaps for as
long as the file stays. A default `init` therefore leaves the repo lint-clean, and `--example`
is the deliberate choice to trade that for a worked example of the format.

- `init` does not write a starter spec by default. `[example-opt-in]`
- `init --example` writes a starter spec file. `[example-writes-starter-spec]`
- `init --skill-only` writes the skill and nothing else. `[skill-only-writes-skill]`
- `--example`, `--skill-only` and `--global` are rejected together. `[scope-flags-exclusive]`

## Keeping projected files fresh

Projected files are thin on purpose: they carry the format cheat-sheet, which rarely changes,
and defer the rest to `spec-trace docs`. Each file has one of three policies, and the policy
decides what `--update` does to it. A **generated** file is owned by the tool and rewritten
whole. A **spliced** file is rewritten between marker comments, so hand-written text around it
survives. A **seeded** file — the specs README — is written once and then belongs to the user,
because `init` asks for hand-written content there.

- `init` does not overwrite a file that already exists. `[update-preserves-existing]`
- `init --update` rewrites the generated files it owns. `[update-rewrites]`
- `init --update` never rewrites the specs README. `[readme-not-overwritten]`
  - `init --update` never rewrites a starter spec either. `[example-not-overwritten]`
- `init` reports the specs README as yours, not as skipped. `[readme-reported-as-yours]`
- The `AGENTS.md` section is wrapped in marker comments. `[update-markers]`
- `init` appends its section to an existing `AGENTS.md`. `[update-appends-to-existing]`
- `init --update` replaces only the marked region. `[update-splices-region]`

## Installing for one developer

A repo-committed skill reaches every contributor and every cloud agent by cloning. The global
install is the personal alternative for one developer across many repos.

- `init --global` installs a skill under the home Claude directory. `[global-installs-skill]`
- The global skill defers all convention content to `spec-trace docs`. `[global-version-independent]`
- The global skill applies only in repos that use the convention. `[global-conditional-trigger]`
- `init` reports when a repo skill and a global skill both exist. `[global-overlap-reported]`
