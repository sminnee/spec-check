"""Helpers for building spec and test fixtures.

The reference marker is assembled from parts rather than written out, so this
file contains no literal spec reference for the checker to pick up. That keeps
``tests/test_spec_linked.py`` scannable: every marker in it is a real
cross-reference.
"""

from __future__ import annotations

from pathlib import Path

# Assembled so the literal marker never appears in the source.
_MARKER = "SPEC" + ":"

# Keycode wrapper: a kebab-case ID in square brackets, in backticks.
KEYCODE = "`[{id}]`"


def spec_bullet(behaviour: str, test_id: str, *, indent: int = 0) -> str:
    """Build one spec point bullet, with a trailing newline."""
    pad = " " * indent
    return f"{pad}- {behaviour} {KEYCODE.format(id=test_id)}\n"


def ref_line(target: str, *, comment: str = "#") -> str:
    """Build a spec reference comment line, with a trailing newline."""
    return f"{comment} {_MARKER} {target}\n"


# Keywords are held as data so the fixture builders below contain no literal
# test-function definition. Without this, the checker counts every fixture
# function in this repo's own tests as a real, unspecified test.
_DEF = "def"
_TEST_CALL = "test"


def py_test(name: str, *, body: str = "pass") -> str:
    """Build a Python test function, with a trailing newline."""
    return f"{_DEF} {name}():\n    {body}\n"


def ts_test(name: str) -> str:
    """Build a TypeScript test call, with a trailing newline."""
    return f"{_TEST_CALL}('{name}', () => {{}});\n"


def write_spec(tmp_path: Path, body: str) -> Path:
    """Write a spec file and return its path."""
    path = tmp_path / "spec.md"
    path.write_text(body if body.startswith("#") else f"# x\n\n{body}", encoding="utf-8")
    return path


def build_repo(
    root: Path,
    spec_files: dict[str, str],
    test_files: dict[str, str] | None = None,
    *,
    specs_dir: str = "docs/specs",
) -> Path:
    """Create a repo with spec files under specs_dir and any test files."""
    specs = root / specs_dir
    for rel, body in spec_files.items():
        path = specs / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        text = body if body.lstrip().startswith("#") else f"# {Path(rel).with_suffix('')}\n\n{body}"
        path.write_text(text, encoding="utf-8")
    for rel, body in (test_files or {}).items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return root
