"""Scaffold the spec convention into a repo, or into ~/.claude globally.

The convention is the product; the checker only lints it. ``init`` therefore
installs the agent instructions as well as the starter spec files.

Projected files are kept thin and regenerable. Content that changes with the
tool lives in the package and is reached with ``spec-trace docs``; the repo
copy carries only what rarely changes. ``--update`` rewrites the generated
region between marker comments, leaving hand-written text alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from .config import Config

MARKER_START = "<!-- spec-trace:begin (generated; edit above or below, not inside) -->"
MARKER_END = "<!-- spec-trace:end -->"

SKILL_DIR = ".claude/skills/specs"
AGENTS_FILE = "AGENTS.md"


@dataclass
class InitResult:
    created: list[str]
    updated: list[str]
    skipped: list[str]

    def render(self) -> str:
        lines: list[str] = [f"  created  {path}" for path in self.created]
        lines.extend(f"  updated  {path}" for path in self.updated)
        lines.extend(f"  exists   {path} (use --update to rewrite)" for path in self.skipped)
        return "\n".join(lines) if lines else "  nothing to do"


def read_template(name: str) -> str:
    """Read a bundled template from inside the package."""
    return (resources.files("spec_trace.templates") / name).read_text(encoding="utf-8")


def render(name: str, config: Config) -> str:
    """Read a template and substitute config-derived placeholders."""
    text = read_template(name)
    return text.replace("{{SPECS_DIR}}", config.specs_dir).replace("{{MAX_LENGTH}}", str(config.max_behaviour_length))


def wrap_generated(body: str) -> str:
    """Wrap generated content in markers so --update can rewrite it."""
    return f"{MARKER_START}\n{body.rstrip()}\n{MARKER_END}\n"


def splice(existing: str, body: str) -> str | None:
    """Replace the marked region in ``existing``. None when no markers found."""
    start = existing.find(MARKER_START)
    end = existing.find(MARKER_END)
    if start == -1 or end == -1 or end < start:
        return None
    tail = existing[end + len(MARKER_END) :]
    return existing[:start] + wrap_generated(body).rstrip("\n") + tail


def _write_file(path: Path, content: str, *, update: bool, result: InitResult, root: Path) -> None:
    rel = str(path.relative_to(root))
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        result.created.append(rel)
        return
    if not update:
        result.skipped.append(rel)
        return
    path.write_text(content, encoding="utf-8")
    result.updated.append(rel)


def _install_agents_section(root: Path, config: Config, *, update: bool, result: InitResult) -> None:
    """Add or refresh the AGENTS.md section, preserving hand-written text."""
    path = root / AGENTS_FILE
    body = render("agents_section.md", config)
    rel = AGENTS_FILE

    if not path.exists():
        path.write_text(wrap_generated(body), encoding="utf-8")
        result.created.append(rel)
        return

    existing = path.read_text(encoding="utf-8")
    spliced = splice(existing, body)
    if spliced is not None:
        if not update:
            result.skipped.append(rel)
            return
        path.write_text(spliced, encoding="utf-8")
        result.updated.append(rel)
        return

    if MARKER_START not in existing:
        appended = existing.rstrip("\n") + "\n\n" + wrap_generated(body)
        path.write_text(appended, encoding="utf-8")
        result.updated.append(rel)


def init_repo(root: Path, config: Config, *, update: bool = False) -> InitResult:
    """Scaffold specs dir, starter spec, skill stub, and AGENTS.md section."""
    result = InitResult(created=[], updated=[], skipped=[])

    specs_dir = root / config.specs_dir
    _write_file(specs_dir / "README.md", render("specs_readme.md", config), update=update, result=result, root=root)
    _write_file(
        specs_dir / "example" / "behaviour.md",
        read_template("starter_spec.md"),
        update=update,
        result=result,
        root=root,
    )
    _write_file(
        root / SKILL_DIR / "SKILL.md",
        render("skill.md", config),
        update=update,
        result=result,
        root=root,
    )
    _install_agents_section(root, config, update=update, result=result)
    return result


def global_skill_dir() -> Path:
    return Path.home() / ".claude" / "skills" / "spec-trace"


def init_global(*, update: bool = False) -> InitResult:
    """Install a version-independent skill stub into ~/.claude.

    The global stub deliberately carries no inline convention content, so it
    never goes stale: it names the trigger conditions and defers to
    ``spec-trace docs`` at use time. That makes it correct whether the tool was
    installed with ``uv tool install`` or is run through ``uvx``.
    """
    result = InitResult(created=[], updated=[], skipped=[])
    target = global_skill_dir() / "SKILL.md"
    body = read_template("global_skill.md")

    if target.exists() and not update:
        result.skipped.append(str(target))
        return result

    target.parent.mkdir(parents=True, exist_ok=True)
    existed = target.exists()
    target.write_text(body, encoding="utf-8")
    (result.updated if existed else result.created).append(str(target))
    return result


def detect_overlap(root: Path) -> str | None:
    """Warn when a repo skill and the global skill would both apply."""
    repo_skill = root / SKILL_DIR / "SKILL.md"
    if repo_skill.exists() and global_skill_dir().joinpath("SKILL.md").exists():
        return (
            f"Note: both {SKILL_DIR}/SKILL.md and the global skill at "
            f"{global_skill_dir()} exist. The repo copy takes precedence; the global "
            "one stays inert here."
        )
    return None
