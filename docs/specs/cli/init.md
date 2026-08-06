# cli/init

> Scaffolds the convention into a repo: starter specs plus the agent instructions that make
> specs get written with the work instead of after a gate failure.

## What init writes

The convention is the product, and the checker only lints it. `init` therefore installs the
instructions an agent reads while it plans, not only the directory to put specs in.

- `init` creates the specs directory with a landing page. `[init-specs-readme]`
- `init` creates a starter spec file. `[init-starter-spec]`
- `init` creates a Claude Code skill in the repo. `[init-skill]`
- `init` adds a section to `AGENTS.md`. `[init-agents-section]`
- The scaffolded specs pass the gate. `[init-scaffold-passes]`
- Templates fill in the configured specs directory. `[init-substitutes-config]`

## Keeping projected files fresh

Projected files are thin on purpose: they carry the format cheat-sheet, which rarely changes,
and defer the rest to `spec-trace docs`. What does change is rewritten between marker comments,
so hand-written text around it survives.

- `init` does not overwrite a file that already exists. `[update-preserves-existing]`
- `init --update` rewrites generated files. `[update-rewrites]`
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
