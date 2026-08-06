"""Parse specs and tests, then cross-reference them.

A spec point is a markdown bullet whose behaviour text ends in a keycode:
``- Results can be filtered to a date range. `[date-filter-range]` ``. A test
cites one with a ``SPEC: file#id`` comment directly above the test function.

This module holds the parsing and the cross-reference. Rendering lives in
``report.py``; the two are kept apart so ``--json`` and the text view read the
same ``Results``.
"""

from __future__ import annotations

import difflib
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .config import Config

# A spec point is a bullet whose behaviour text is followed by a trailing
# keycode wrapped as `[kebab-case-id]`. Group 1 = indent (distinguishes nested
# items), group 2 = behaviour text, group 3 = the test ID. Matched after
# wrapped continuation lines are joined, so the keycode is reliably last.
BULLET_SPEC_RE = re.compile(r"^(\s*)-\s+(.*?)\s*`\[([a-z0-9][a-z0-9-]*)\]`\s*$")
# Start of any new bullet (used to detect where a wrapped bullet ends).
BULLET_START_RE = re.compile(r"^\s*-\s+")


@dataclass
class SpecPoint:
    spec_path: str  # e.g. "warehouse/data-model"
    test_id: str  # e.g. "dataset-naming"
    line: int


@dataclass
class SpecRef:
    file_path: str
    spec_path: str
    test_id: str
    line: int
    test_name: str | None = None
    suggestion: str | None = None


@dataclass
class MalformedRef:
    file_path: str
    token: str
    line: int


@dataclass
class UnspecifiedTest:
    file_path: str
    test_name: str
    line: int


@dataclass
class OverLongRow:
    spec_path: str
    line: int
    length: int
    text: str


@dataclass
class Results:
    spec_points: list[SpecPoint] = field(default_factory=list)
    spec_refs: list[SpecRef] = field(default_factory=list)
    unspecified_tests: list[UnspecifiedTest] = field(default_factory=list)
    untested_specs: list[SpecPoint] = field(default_factory=list)
    orphaned_refs: list[SpecRef] = field(default_factory=list)
    malformed_refs: list[MalformedRef] = field(default_factory=list)
    duplicate_ids: list[SpecPoint] = field(default_factory=list)
    over_long_rows: list[OverLongRow] = field(default_factory=list)
    unspecified_file_count: int = 0
    # Maps "spec_path#test_id" -> set of test type labels ("python", "e2e", ...).
    tested_types: dict[str, set[str]] = field(default_factory=dict)
    specs_dir: str = "docs/specs"
    max_behaviour_length: int = 100

    @property
    def failed(self) -> bool:
        """The gate fails only on referential integrity, never on coverage."""
        return bool(self.over_long_rows or self.duplicate_ids or self.orphaned_refs or self.malformed_refs)


def find_spec_files(root: Path, config: Config) -> list[Path]:
    """Find all spec markdown files, excluding README.md.

    No path filtering happens here: ``analyse`` always needs the complete spec
    set to resolve references, and narrows only what it reports.
    """
    specs_dir = root / config.specs_dir
    if not specs_dir.is_dir():
        return []
    return [path for path in sorted(specs_dir.rglob("*.md")) if path.name != "README.md"]


def _logical_bullets(content: str) -> list[tuple[int, str]]:
    """Yield (start_line, joined_text) for each bullet, unwrapping continuations.

    Prettier (``proseWrap: always``) re-flows a long bullet across several
    lines: the marker and the start of the text on the first line, and the
    remainder -- including a trailing ```[id]``` keycode -- on indented
    continuation lines. To find the keycode reliably we stitch each bullet back
    into one logical line: a bullet line plus every following line that is
    indented, non-blank, and not itself the start of a new bullet.
    """
    lines = content.splitlines()
    bullets: list[tuple[int, str]] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if BULLET_START_RE.match(line):
            start_line = i + 1
            parts = [line.rstrip()]
            i += 1
            while i < n:
                nxt = lines[i]
                # A continuation is an indented, non-blank line that is not a
                # new bullet. Blank lines, new bullets and headings end it.
                if nxt.strip() and nxt[:1] in (" ", "\t") and not BULLET_START_RE.match(nxt):
                    parts.append(nxt.strip())
                    i += 1
                    continue
                break
            bullets.append((start_line, " ".join(parts)))
        else:
            i += 1
    return bullets


def parse_spec_file(path: Path, spec_path: str, max_behaviour_length: int) -> tuple[list[SpecPoint], list[OverLongRow]]:
    """Parse a spec file for test IDs in bullet-list spec points.

    A spec point is any (possibly wrapped) bullet whose behaviour text is
    followed by a trailing ```[id]``` keycode. Plain prose bullets and table
    rows are skipped. Duplicate detection is done across files in ``analyse``.
    """
    points: list[SpecPoint] = []
    over_long: list[OverLongRow] = []
    content = path.read_text(encoding="utf-8")

    for line_no, text in _logical_bullets(content):
        match = BULLET_SPEC_RE.match(text)
        if not match:
            continue
        # The length check measures the behaviour text only -- the keycode and
        # the bullet marker are already excluded by the regex groups.
        behaviour = match.group(2)
        test_id = match.group(3)
        points.append(SpecPoint(spec_path=spec_path, test_id=test_id, line=line_no))
        if len(behaviour) > max_behaviour_length:
            over_long.append(OverLongRow(spec_path=spec_path, line=line_no, length=len(behaviour), text=behaviour))
    return points, over_long


def find_test_files(root: Path, config: Config) -> list[Path]:
    """Walk the tree for files matching any configured language's test globs."""
    results: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in config.exclude_dirs]
        for name in filenames:
            if config.language_for(name) is None:
                continue
            path = Path(dirpath) / name
            if config.is_excluded_file(str(path.relative_to(root))):
                continue
            results.append(path)
    return sorted(results)


def parse_test_file(
    path: Path, root: Path, config: Config, spec_ref_re: re.Pattern[str] | None = None
) -> tuple[list[SpecRef], list[UnspecifiedTest], list[MalformedRef]]:
    """Extract SPEC: refs and unreferenced test functions from one test file.

    A ``SPEC:`` comment attaches to the next test function below it; several
    may stack. This heuristic is deliberately loose -- it is a lint, not a
    parser.
    """
    language = config.language_for(path.name)
    if language is None:
        return [], [], []

    # The regex depends only on config, so `analyse` builds it once and passes
    # it in; standalone callers get it built here.
    if spec_ref_re is None:
        spec_ref_re = config.spec_ref_re()
    rel_path = str(path.relative_to(root))
    refs: list[SpecRef] = []
    unspecified: list[UnspecifiedTest] = []
    malformed: list[MalformedRef] = []
    pending: list[tuple[str, str, int]] = []

    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        ref_match = spec_ref_re.search(line)
        if ref_match:
            token = ref_match.group(1)
            if "#" in token:
                spec_path, test_id = token.rsplit("#", 1)
                pending.append((spec_path, test_id, line_no))
            else:
                # A token with no `#` names no keycode, so it can never resolve.
                malformed.append(MalformedRef(file_path=rel_path, token=token, line=line_no))
            continue

        func_match = language.test_function.search(line)
        if func_match:
            test_name = func_match.group(1)
            if pending:
                for spec_path, test_id, ref_line in pending:
                    refs.append(
                        SpecRef(
                            file_path=rel_path,
                            spec_path=spec_path,
                            test_id=test_id,
                            line=ref_line,
                            test_name=test_name,
                        )
                    )
                pending = []
            else:
                unspecified.append(UnspecifiedTest(file_path=rel_path, test_name=test_name, line=line_no))

    # Trailing refs that never reached a test function still count as refs, so
    # a typo'd ID is reported rather than silently dropped.
    for spec_path, test_id, ref_line in pending:
        refs.append(SpecRef(file_path=rel_path, spec_path=spec_path, test_id=test_id, line=ref_line))

    return refs, unspecified, malformed


def _test_type_for_path(rel_path: str, config: Config) -> str:
    """Label a test file by configured path prefix, else by language name."""
    configured = config.test_type_for(rel_path)
    if configured is not None:
        return configured
    language = config.language_for(Path(rel_path).name)
    return language.name if language else "unknown"


def suggest_id(ref: SpecRef, known_keys: list[str]) -> str | None:
    """Suggest the closest known spec key for an orphaned ref.

    Typo'd IDs are the most common failure, so an orphan error is far more
    useful when it names the intended target.
    """
    key = f"{ref.spec_path}#{ref.test_id}"
    matches = difflib.get_close_matches(key, known_keys, n=1, cutoff=0.75)
    if matches and matches[0] != key:
        return matches[0]
    # Fall back to matching the bare ID against IDs in the cited file.
    same_file = [k for k in known_keys if k.startswith(f"{ref.spec_path}#")]
    ids = [k.split("#", 1)[1] for k in same_file]
    id_matches = difflib.get_close_matches(ref.test_id, ids, n=1, cutoff=0.7)
    if id_matches:
        return f"{ref.spec_path}#{id_matches[0]}"
    return None


def analyse(root: Path, config: Config | None = None, path_filter: str | None = None) -> Results:
    """Run the full analysis.

    ``path_filter`` narrows which spec points are *reported*, but the full spec
    set is always parsed so that orphaned refs are detected identically however
    the tool is invoked.
    """
    config = config or Config()
    results = Results(specs_dir=config.specs_dir, max_behaviour_length=config.max_behaviour_length)

    specs_root = root / config.specs_dir
    spec_lookup: dict[str, SpecPoint] = {}  # every known "spec_path#test_id"
    seen_keys: set[str] = set()

    # Parse every spec file for the lookup table, and record the filtered
    # subset separately as the reportable spec points.
    for spec_file in find_spec_files(root, config):
        rel = spec_file.relative_to(specs_root)
        spec_path = str(rel.with_suffix(""))
        points, over_long = parse_spec_file(spec_file, spec_path, config.max_behaviour_length)

        in_scope = _in_scope(spec_path, path_filter)
        if in_scope:
            results.spec_points.extend(points)
            results.over_long_rows.extend(over_long)

        for point in points:
            key = f"{point.spec_path}#{point.test_id}"
            # Per-file uniqueness: tests reference IDs as `file#id`, so the same
            # id in two different files is fine; reusing it within one file is
            # a duplicate.
            if key in seen_keys:
                if in_scope:
                    results.duplicate_ids.append(point)
            else:
                seen_keys.add(key)
            # Keep the first occurrence, which is the one duplicate detection
            # treats as canonical.
            spec_lookup.setdefault(key, point)

    # Parse every test file. The reference regex depends only on config, so
    # build it once rather than per file.
    spec_ref_re = config.spec_ref_re()
    for test_file in find_test_files(root, config):
        refs, unspecified, malformed = parse_test_file(test_file, root, config, spec_ref_re)
        results.spec_refs.extend(refs)
        # A malformed token names no spec path, so there is nothing to scope it
        # by: it is reported however the tool is invoked.
        results.malformed_refs.extend(malformed)
        if not path_filter:
            results.unspecified_tests.extend(unspecified)

    if not path_filter:
        results.unspecified_file_count = len({t.file_path for t in results.unspecified_tests})

    # Which spec points have a test, and of what type.
    for ref in results.spec_refs:
        key = f"{ref.spec_path}#{ref.test_id}"
        label = _test_type_for_path(ref.file_path, config)
        results.tested_types.setdefault(key, set()).add(label)

    for point in results.spec_points:
        key = f"{point.spec_path}#{point.test_id}"
        if key not in results.tested_types:
            results.untested_specs.append(point)

    # Orphans are always checked against the complete spec set.
    known_keys = sorted(spec_lookup)
    for ref in results.spec_refs:
        key = f"{ref.spec_path}#{ref.test_id}"
        if key in spec_lookup:
            continue
        if not _in_scope(ref.spec_path, path_filter):
            continue
        ref.suggestion = suggest_id(ref, known_keys)
        results.orphaned_refs.append(ref)

    return results


def _in_scope(spec_path: str, path_filter: str | None) -> bool:
    """Is this spec path within the requested filter prefix?"""
    if not path_filter:
        return True
    prefix = path_filter.rstrip("/")
    return spec_path == prefix or spec_path.startswith(prefix + "/")
