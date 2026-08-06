"""Configuration loading for spec-trace.

Config comes from ``[tool.spec-trace]`` in ``pyproject.toml`` or from a
``spec-trace.toml`` file at the repo root. Both are TOML, read with the
stdlib ``tomllib``. Zero config is a supported mode: the built-in Python and
TypeScript language entries cover the common case.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path

DEFAULT_SPECS_DIR = "docs/specs"
DEFAULT_MAX_BEHAVIOUR_LENGTH = 100
DEFAULT_EXCLUDE_DIRS = ("node_modules", ".venv", "dist", "build", "__pycache__", ".git")

# Config file names, in the order they are searched.
PYPROJECT_NAME = "pyproject.toml"
STANDALONE_NAME = "spec-trace.toml"


class ConfigError(ValueError):
    """Raised when a config file is present but malformed."""


@dataclass(frozen=True)
class Language:
    """One language's test-file conventions.

    ``test_globs`` are filename suffixes or ``fnmatch``-style patterns matched
    against the file name. ``comment`` is the line-comment token that a
    ``SPEC:`` reference may follow. ``test_function`` is a regex whose first
    group is the test name.
    """

    name: str
    test_globs: tuple[str, ...]
    comment: str
    test_function: re.Pattern[str]


BUILTIN_LANGUAGES: tuple[Language, ...] = (
    Language(
        name="python",
        test_globs=("*_test.py", "test_*.py"),
        comment="#",
        test_function=re.compile(r"(?:async\s+)?def\s+(test_\w+)"),
    ),
    Language(
        name="typescript",
        test_globs=("*.test.ts", "*.test.tsx", "*.spec.ts", "*.spec.tsx"),
        comment="//",
        test_function=re.compile(r"(?:it|test)\s*\(\s*['\"]([^'\"]+)['\"]"),
    ),
)


@dataclass(frozen=True)
class Config:
    specs_dir: str = DEFAULT_SPECS_DIR
    max_behaviour_length: int = DEFAULT_MAX_BEHAVIOUR_LENGTH
    exclude_dirs: frozenset[str] = frozenset(DEFAULT_EXCLUDE_DIRS)
    languages: tuple[Language, ...] = BUILTIN_LANGUAGES
    # Path prefix -> label, e.g. {"integration-tests/": "e2e"}.
    test_types: tuple[tuple[str, str], ...] = ()
    # Repo-relative path globs whose test files are not scanned at all. For
    # files that contain SPEC: text as data rather than as a real reference.
    exclude_files: tuple[str, ...] = ()

    def is_excluded_file(self, rel_path: str) -> bool:
        """Is this repo-relative test path excluded from scanning?"""
        return any(fnmatch(rel_path, pattern) for pattern in self.exclude_files)

    @property
    def comment_tokens(self) -> tuple[str, ...]:
        """Distinct comment tokens across all configured languages."""
        seen: list[str] = []
        for language in self.languages:
            if language.comment not in seen:
                seen.append(language.comment)
        return tuple(seen)

    def spec_ref_re(self) -> re.Pattern[str]:
        """Build the ``SPEC:`` reference regex for the configured comment tokens."""
        alternatives = "|".join(re.escape(token) for token in self.comment_tokens)
        return re.compile(rf"(?:{alternatives})\s*SPEC:\s*(\S+)")

    def language_for(self, file_name: str) -> Language | None:
        """Return the language whose test globs match this file name."""
        for language in self.languages:
            if any(fnmatch(file_name, pattern) for pattern in language.test_globs):
                return language
        return None

    def test_type_for(self, rel_path: str) -> str | None:
        """Return the configured label for a test path prefix, if any."""
        for prefix, label in self.test_types:
            if rel_path.startswith(prefix):
                return label
        return None


def find_config_file(root: Path) -> Path | None:
    """Return the config file to read, preferring spec-trace.toml."""
    standalone = root / STANDALONE_NAME
    if standalone.is_file():
        return standalone
    pyproject = root / PYPROJECT_NAME
    if pyproject.is_file():
        return pyproject
    return None


def _parse_language(raw: dict[str, object], index: int) -> Language:
    name = raw.get("name")
    if not isinstance(name, str) or not name:
        raise ConfigError(f"languages[{index}]: 'name' is required and must be a string")

    globs = raw.get("test_glob", raw.get("test_globs"))
    if isinstance(globs, str):
        glob_tuple = (globs,)
    elif isinstance(globs, list) and all(isinstance(g, str) for g in globs) and globs:
        glob_tuple = tuple(str(g) for g in globs)
    else:
        raise ConfigError(f"languages[{index}] ({name}): 'test_glob' must be a string or a non-empty list of strings")

    comment = raw.get("comment")
    if not isinstance(comment, str) or not comment:
        raise ConfigError(f"languages[{index}] ({name}): 'comment' is required and must be a string")

    pattern = raw.get("test_function")
    if not isinstance(pattern, str) or not pattern:
        raise ConfigError(f"languages[{index}] ({name}): 'test_function' is required and must be a string")
    try:
        compiled = re.compile(pattern)
    except re.error as exc:
        raise ConfigError(f"languages[{index}] ({name}): 'test_function' is not a valid regex: {exc}") from exc
    if compiled.groups < 1:
        raise ConfigError(f"languages[{index}] ({name}): 'test_function' must have a capture group for the test name")

    return Language(name=name, test_globs=glob_tuple, comment=comment, test_function=compiled)


def _config_from_table(table: dict[str, object]) -> Config:
    specs_dir = table.get("specs_dir", DEFAULT_SPECS_DIR)
    if not isinstance(specs_dir, str):
        raise ConfigError("'specs_dir' must be a string")

    max_length = table.get("max_behaviour_length", DEFAULT_MAX_BEHAVIOUR_LENGTH)
    if not isinstance(max_length, int) or isinstance(max_length, bool) or max_length < 1:
        raise ConfigError("'max_behaviour_length' must be a positive integer")

    raw_excludes = table.get("exclude_dirs", list(DEFAULT_EXCLUDE_DIRS))
    if not isinstance(raw_excludes, list) or not all(isinstance(d, str) for d in raw_excludes):
        raise ConfigError("'exclude_dirs' must be a list of strings")

    raw_languages = table.get("languages")
    if raw_languages is None:
        languages = BUILTIN_LANGUAGES
    elif isinstance(raw_languages, list) and raw_languages:
        parsed: list[Language] = []
        for index, entry in enumerate(raw_languages):
            if not isinstance(entry, dict):
                raise ConfigError(f"languages[{index}]: each language must be a table")
            parsed.append(_parse_language(entry, index))
        languages = tuple(parsed)
    else:
        raise ConfigError("'languages' must be a non-empty array of tables")

    raw_exclude_files = table.get("exclude_files", [])
    if not isinstance(raw_exclude_files, list) or not all(isinstance(p, str) for p in raw_exclude_files):
        raise ConfigError("'exclude_files' must be a list of path globs")

    raw_types = table.get("test_types", {})
    if not isinstance(raw_types, dict) or not all(isinstance(v, str) for v in raw_types.values()):
        raise ConfigError("'test_types' must be a table mapping path prefixes to labels")
    # Longest prefix first, so a more specific prefix wins.
    test_types = tuple(sorted(((str(k), str(v)) for k, v in raw_types.items()), key=lambda kv: -len(kv[0])))

    return Config(
        specs_dir=specs_dir,
        max_behaviour_length=max_length,
        exclude_dirs=frozenset(str(d) for d in raw_excludes),
        languages=languages,
        test_types=test_types,
        exclude_files=tuple(str(p) for p in raw_exclude_files),
    )


def load_config(root: Path) -> Config:
    """Load config for ``root``, falling back to defaults when absent."""
    path = find_config_file(root)
    if path is None:
        return Config()

    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path.name}: invalid TOML: {exc}") from exc
    except OSError as exc:
        raise ConfigError(f"{path.name}: cannot be read: {exc}") from exc

    if path.name == PYPROJECT_NAME:
        tool = data.get("tool")
        table = tool.get("spec-trace") if isinstance(tool, dict) else None
    else:
        # A standalone file may nest under [tool.spec-trace] or be flat.
        tool = data.get("tool")
        nested = tool.get("spec-trace") if isinstance(tool, dict) else None
        table = nested if isinstance(nested, dict) else data

    if not isinstance(table, dict):
        return Config()

    try:
        return _config_from_table(table)
    except ConfigError as exc:
        raise ConfigError(f"{path.name}: {exc}") from exc


@dataclass
class ResolvedRoot:
    """A repo root plus the config that applies to it."""

    root: Path
    config: Config = field(default_factory=Config)


def find_repo_root(start: Path) -> Path:
    """Walk upward for a config file or .git dir; fall back to ``start``."""
    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / STANDALONE_NAME).is_file() or (candidate / ".git").exists():
            return candidate
        pyproject = candidate / PYPROJECT_NAME
        if pyproject.is_file():
            try:
                data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            except (tomllib.TOMLDecodeError, OSError):
                continue
            tool = data.get("tool")
            if isinstance(tool, dict) and "spec-trace" in tool:
                return candidate
    return current
