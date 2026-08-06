"""Command-line entry point.

``--help`` carries a compressed form of the convention on purpose: it is what
an agent reads on first contact with an unfamiliar command, and it is the
cheapest place to teach the format.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .checker import analyse
from .config import ConfigError, find_repo_root, load_config
from .init_cmd import detect_overlap, init_global, init_repo, read_template
from .report import fail_line, format_json, format_text

EPILOG = """\
the convention:
  A spec point is a markdown bullet ending in a keycode:

      - Results can be filtered to a date range. `[date-filter-range]`

  A test cites it with a SPEC: comment directly above the test function:

      # SPEC: warehouse/querying#date-filter-range
      def test_filters_by_date_range(): ...

  Keycodes are kebab-case and unique within their spec file.

the gate fails on:
  orphaned refs (a test cites an ID that does not exist), malformed refs (a
  SPEC: token with no #keycode), duplicate IDs within a spec file, and bullets
  whose behaviour text is too long. Coverage gaps are advisory: see --warn.

commands:
  init                  scaffold specs and agent instructions into this repo
                        (--update to refresh, --example for a starter spec,
                        --skill-only for the skill alone, --global for ~/.claude)
  docs                  print the full spec convention

examples:
  spec-trace                     lint the repo
  spec-trace warehouse/          limit the report to one subsystem
  spec-trace --warn --missing    show coverage gaps
  spec-trace init                scaffold specs and agent instructions
  spec-trace init --example      also write a starter spec to copy the format from
  spec-trace docs                print the full convention
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spec-trace",
        description="Check bidirectional traceability between behavioural specs and tests.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"spec-trace {__version__}")
    parser.add_argument(
        "path",
        nargs="?",
        default=None,
        help="limit the report to spec files under this prefix (e.g. 'warehouse/')",
    )
    parser.add_argument("--root", type=Path, default=None, help="repo root to scan (default: auto-detect)")

    view = parser.add_mutually_exclusive_group()
    view.add_argument("--ok", action="store_true", help="show only tested spec points")
    view.add_argument("--missing", action="store_true", help="show only untested spec points")
    view.add_argument("--orphan", action="store_true", help="show only orphaned test references")

    parser.add_argument("--warn", action="store_true", help="include advisory coverage sections")
    parser.add_argument("--warn-unspecified", action="store_true", help="list individual unspecified tests")
    parser.add_argument("--json", action="store_true", help="machine-readable JSON output")

    return parser


def build_init_parser() -> argparse.ArgumentParser:
    """Parser for the `init` subcommand.

    The subcommands are separate parsers rather than argparse subparsers,
    because a subparser would claim the positional `path` argument: argparse
    would read `spec-trace warehouse/` as an unknown command instead of a
    path filter.
    """
    parser = argparse.ArgumentParser(prog="spec-trace init", description="Scaffold the spec convention into this repo.")
    parser.add_argument("--update", action="store_true", help="rewrite generated regions of existing files")

    # These three each decide what gets written, so any pair of them is a
    # contradiction. Without the group the narrower flag wins in silence and
    # the run still exits 0, reporting success for work it did not do.
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--example", action="store_true", help="also write a starter spec file to copy the format from")
    scope.add_argument(
        "--skill-only",
        dest="skill_only",
        action="store_true",
        help="write only the Claude Code skill, no specs directory",
    )
    scope.add_argument(
        "--global", dest="global_install", action="store_true", help="install the skill into ~/.claude instead"
    )
    parser.add_argument("--root", type=Path, default=None, help="repo root (default: auto-detect)")
    return parser


def _run_init(args: argparse.Namespace) -> int:
    if args.global_install:
        result = init_global(update=args.update)
        print("spec-trace init --global")
        print(result.render())
        return 0

    root = args.root or find_repo_root(Path.cwd())
    config = load_config(root)
    result = init_repo(root, config, update=args.update, example=args.example, skill_only=args.skill_only)
    print(f"spec-trace init in {root}")
    print(result.render())

    overlap = detect_overlap(root)
    if overlap:
        print()
        print(overlap)

    # Only on the run that creates the README. On a re-run the file is already
    # the user's, and telling them to go and describe their app is noise.
    if any(rel.endswith("README.md") for rel in result.created):
        print()
        if args.example:
            print("Next: describe your app in the specs README, replace the starter spec, and run spec-trace.")
        else:
            print("Next: describe your app in the specs README, write your first spec, and run spec-trace.")
    return 0


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)

    # Dispatch subcommands before the main parser runs, so the positional
    # `path` argument stays free for a spec-path filter.
    if raw and raw[0] == "docs":
        print(read_template("convention.md"), end="")
        return 0
    if raw and raw[0] == "init":
        return _run_init(build_init_parser().parse_args(raw[1:]))

    parser = build_parser()
    args = parser.parse_args(raw)

    root = args.root or find_repo_root(Path.cwd())
    try:
        config = load_config(root)
    except ConfigError as exc:
        print(f"spec-trace: {exc}", file=sys.stderr)
        return 2

    specs_dir = root / config.specs_dir
    if not specs_dir.is_dir():
        print(f"spec-trace: no specs directory at {specs_dir}", file=sys.stderr)
        print("Run `spec-trace init` to scaffold one, or set specs_dir in config.", file=sys.stderr)
        return 2

    results = analyse(root, config, path_filter=args.path)

    if args.json:
        print(format_json(results))
    else:
        print(
            format_text(
                results,
                warn_unspecified=args.warn_unspecified,
                show_ok=args.ok,
                show_missing=args.missing,
                show_orphan=args.orphan,
                show_warnings=args.warn or args.warn_unspecified,
            )
        )
        if results.failed:
            print(fail_line(results))

    return 1 if results.failed else 0


if __name__ == "__main__":
    sys.exit(main())
