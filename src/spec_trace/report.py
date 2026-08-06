"""Render analysis results as text or JSON.

The default view is deliberately terse: ERROR sections only, or a bare ``OK``.
Every ERROR states the fix, because the error output is the only channel
guaranteed to reach an agent that has no skill and no repo instructions.
"""

from __future__ import annotations

import json

from .checker import Results

DOCS_HINT = "Run `spec-trace docs` for the spec convention."

# Longest over-long bullet echoed back before it is elided. This caps the error
# output: the reader needs enough of the bullet to recognise which one it is,
# not the whole of a runaway row.
SNIPPET_LIMIT = 80
ELLIPSIS = "..."


def _fail_sections(results: Results) -> list[str]:
    """The gate-failing sections. Empty when the repo is clean."""
    sections: list[str] = []

    if results.orphaned_refs:
        lines = [f"ERROR: {len(results.orphaned_refs)} orphaned test references"]
        lines.append("  A test cites a spec ID that does not exist. Fix the ID, or add the spec point.")
        by_file: dict[str, list[str]] = {}
        for ref in results.orphaned_refs:
            entry = f"    - SPEC: {ref.spec_path}#{ref.test_id} (line {ref.line})"
            if ref.suggestion:
                entry += f"\n        did you mean `{ref.suggestion}`?"
            by_file.setdefault(ref.file_path, []).append(entry)
        for file_path in sorted(by_file):
            lines.append(f"  {file_path}:")
            lines.extend(by_file[file_path])
        sections.append("\n".join(lines))

    if results.malformed_refs:
        lines = [f"ERROR: {len(results.malformed_refs)} malformed test references"]
        lines.append(
            "  A SPEC: reference must be `file#keycode`. Add the missing `#keycode`, "
            "or delete the token if it is not a reference."
        )
        malformed_by_file: dict[str, list[str]] = {}
        for bad in results.malformed_refs:
            malformed_by_file.setdefault(bad.file_path, []).append(f"    - SPEC: {bad.token} (line {bad.line})")
        for file_path in sorted(malformed_by_file):
            lines.append(f"  {file_path}:")
            lines.extend(malformed_by_file[file_path])
        sections.append("\n".join(lines))

    if results.duplicate_ids:
        lines = [f"ERROR: {len(results.duplicate_ids)} duplicate spec IDs"]
        lines.append("  Test IDs must be unique within a spec file. Rename one of each pair.")
        for point in results.duplicate_ids:
            lines.append(f"  {point.spec_path}: {point.test_id} (line {point.line})")
        sections.append("\n".join(lines))

    if results.over_long_rows:
        lines = [f"ERROR: {len(results.over_long_rows)} spec rows exceed {results.max_behaviour_length} characters"]
        lines.append("  Split the bullet into one spec point per independently testable behaviour.")
        for row in results.over_long_rows:
            snippet = (
                row.text if len(row.text) <= SNIPPET_LIMIT else row.text[: SNIPPET_LIMIT - len(ELLIPSIS)] + ELLIPSIS
            )
            lines.append(f"  {results.specs_dir}/{row.spec_path}.md:{row.line}  ({row.length}c) {snippet}")
        sections.append("\n".join(lines))

    return sections


def _coverage_section(results: Results, *, show_ok: bool) -> str:
    """Per-spec-file coverage listing for --ok / --missing."""
    by_spec: dict[str, list[tuple[str, bool, list[str]]]] = {}
    for point in results.spec_points:
        key = f"{point.spec_path}#{point.test_id}"
        types = sorted(results.tested_types.get(key, set()))
        by_spec.setdefault(point.spec_path, []).append((point.test_id, bool(types), types))

    heading = "=== Tested Spec Points ===" if show_ok else "=== Untested Spec Points ==="
    lines = [heading]
    for spec_path in sorted(by_spec):
        points = by_spec[spec_path]
        total = len(points)
        tested = sum(1 for point in points if point[1])
        selected = [p for p in points if (p[1] if show_ok else not p[1])]
        if not selected:
            continue
        marker = "✓ " if tested == total else "  "
        lines.append(f"{marker}{spec_path} ({tested}/{total} tested):")
        for test_id, is_tested, types in selected:
            if is_tested:
                lines.append(f"    ✓ {test_id:<36s}[{', '.join(types)}]")
            else:
                lines.append(f"    ✗ {test_id:<36s}MISSING")

    if len(lines) == 1:
        lines.append("  none")
    return "\n".join(lines)


def _malformed_lines(results: Results) -> list[str]:
    """Render malformed references for the --orphan view.

    A malformed reference is a broken reference, so it belongs in the view a
    user reaches for when the gate fails on one. Without it, `--orphan` reports
    "no orphaned references" while the run exits 1, and names nothing that
    would explain why.
    """
    if not results.malformed_refs:
        return []
    lines = ["=== Malformed Test References ==="]
    by_file: dict[str, list[str]] = {}
    for ref in results.malformed_refs:
        by_file.setdefault(ref.file_path, []).append(f"    - SPEC: {ref.token} (line {ref.line})")
    for file_path in sorted(by_file):
        lines.append(f"  {file_path}:")
        lines.extend(by_file[file_path])
    lines.append("")
    lines.append(f"{len(results.malformed_refs)} malformed references")
    return lines


def _orphan_section(results: Results) -> str:
    malformed = _malformed_lines(results)
    if not results.orphaned_refs:
        if malformed:
            return "\n".join(["No orphaned references found.", "", *malformed])
        return "No orphaned references found."
    lines = ["=== Orphaned Test References ==="]
    by_file: dict[str, list[str]] = {}
    for ref in results.orphaned_refs:
        entry = f"    SPEC: {ref.spec_path}#{ref.test_id} (line {ref.line})"
        if ref.suggestion:
            entry += f"\n        did you mean `{ref.suggestion}`?"
        by_file.setdefault(ref.file_path, []).append(entry)
    for file_path in sorted(by_file):
        lines.append(f"  {file_path}:")
        lines.extend(by_file[file_path])
    lines.append("")
    lines.append(f"{len(results.orphaned_refs)} orphaned references")
    return "\n".join(lines)


def _warn_sections(results: Results, warn_unspecified: bool) -> list[str]:
    """Advisory sections. These never fail the gate."""
    sections: list[str] = []

    if results.untested_specs:
        lines = [f"WARN: {len(results.untested_specs)} spec points have no test"]
        lines.extend(f"  {point.spec_path}#{point.test_id} (line {point.line})" for point in results.untested_specs)
        sections.append("\n".join(lines))

    if results.unspecified_tests:
        if warn_unspecified:
            lines = [
                f"WARN: {len(results.unspecified_tests)} unspecified tests in {results.unspecified_file_count} files"
            ]
            by_file: dict[str, list[str]] = {}
            for test in results.unspecified_tests:
                by_file.setdefault(test.file_path, []).append(f"    {test.test_name} (line {test.line})")
            for file_path in sorted(by_file):
                lines.append(f"  {file_path}:")
                lines.extend(by_file[file_path])
            sections.append("\n".join(lines))
        else:
            sections.append(
                f"WARN: {results.unspecified_file_count} test files have unspecified tests "
                f"(use --warn-unspecified to list)"
            )

    return sections


def _summary(results: Results) -> str:
    parts: list[str] = []
    if results.untested_specs:
        parts.append(f"{len(results.untested_specs)} untested spec points")
    if results.orphaned_refs:
        parts.append(f"{len(results.orphaned_refs)} orphaned refs")
    if results.malformed_refs:
        parts.append(f"{len(results.malformed_refs)} malformed refs")
    if results.duplicate_ids:
        parts.append(f"{len(results.duplicate_ids)} duplicate IDs")
    if results.over_long_rows:
        parts.append(f"{len(results.over_long_rows)} over-long rows")
    if results.unspecified_file_count:
        parts.append(f"{results.unspecified_file_count} files with unspecified tests")
    if not parts:
        return "Summary: all checks passed"
    return "Summary: " + ", ".join(parts)


def format_text(
    results: Results,
    *,
    warn_unspecified: bool = False,
    show_ok: bool = False,
    show_missing: bool = False,
    show_orphan: bool = False,
    show_warnings: bool = False,
) -> str:
    """Render the human-readable report."""
    if show_orphan:
        return _orphan_section(results)
    if show_ok or show_missing:
        return _coverage_section(results, show_ok=show_ok)

    sections = _fail_sections(results)
    if show_warnings:
        sections.extend(_warn_sections(results, warn_unspecified))
        sections.append(_summary(results))

    if not sections:
        return "OK"
    return "\n\n".join(sections)


def format_json(results: Results) -> str:
    """Render the full result set as JSON, ignoring view flags."""
    totals: dict[str, int] = {}
    tested_counts: dict[str, int] = {}
    points_by_spec: dict[str, dict[str, object]] = {}
    for point in results.spec_points:
        key = f"{point.spec_path}#{point.test_id}"
        types = sorted(results.tested_types.get(key, set()))
        totals[point.spec_path] = totals.get(point.spec_path, 0) + 1
        if types:
            tested_counts[point.spec_path] = tested_counts.get(point.spec_path, 0) + 1
        points_by_spec.setdefault(point.spec_path, {})[point.test_id] = {
            "tested": bool(types),
            "types": types,
        }

    coverage = {
        spec_path: {
            "total": total,
            "tested": tested_counts.get(spec_path, 0),
            "points": points_by_spec[spec_path],
        }
        for spec_path, total in totals.items()
    }

    data = {
        "coverage": coverage,
        "untested_specs": [
            {"spec_path": p.spec_path, "test_id": p.test_id, "line": p.line} for p in results.untested_specs
        ],
        "orphaned_refs": [
            {
                "file_path": r.file_path,
                "spec_path": r.spec_path,
                "test_id": r.test_id,
                "line": r.line,
                "suggestion": r.suggestion,
            }
            for r in results.orphaned_refs
        ],
        "malformed_refs": [
            {"file_path": r.file_path, "token": r.token, "line": r.line} for r in results.malformed_refs
        ],
        "duplicate_ids": [
            {"spec_path": p.spec_path, "test_id": p.test_id, "line": p.line} for p in results.duplicate_ids
        ],
        "over_long_rows": [
            {"spec_path": r.spec_path, "line": r.line, "length": r.length, "text": r.text}
            for r in results.over_long_rows
        ],
        "unspecified_tests": [
            {"file_path": t.file_path, "test_name": t.test_name, "line": t.line} for t in results.unspecified_tests
        ],
        "summary": {
            "total_spec_points": len(results.spec_points),
            "untested_spec_count": len(results.untested_specs),
            "orphaned_ref_count": len(results.orphaned_refs),
            "malformed_ref_count": len(results.malformed_refs),
            "duplicate_id_count": len(results.duplicate_ids),
            "over_long_row_count": len(results.over_long_rows),
            "unspecified_test_count": len(results.unspecified_tests),
            "unspecified_file_count": results.unspecified_file_count,
            "failed": results.failed,
        },
    }
    return json.dumps(data, indent=2)


def fail_line(results: Results) -> str:
    """The single-line FAIL summary, pointing at the convention docs."""
    return (
        f"FAIL: {len(results.over_long_rows)} over-long rows, "
        f"{len(results.duplicate_ids)} duplicate IDs, "
        f"{len(results.orphaned_refs)} orphaned refs, "
        f"{len(results.malformed_refs)} malformed refs. {DOCS_HINT}"
    )
