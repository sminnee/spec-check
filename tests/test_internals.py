"""Tests for behaviour that carries no keycode.

The suite in ``test_spec_linked.py`` holds one test per spec point. Behaviour
below the level of a spec point still needs cover, and that is what this file
is: edge cases of the bullet unwrapper, the repo-root fallback, comment-token
de-duplication, snippet truncation, and how ``--json`` treats the view flags.

**These tests are deliberately unspecified.** They appear in the advisory
``--warn`` output and must not be read as drift; a spec point for each would
describe the implementation rather than the behaviour of the tool.

Fixtures come from ``spec_fixtures``, never from literals. A literal ``SPEC:``
marker here would register as a real cross-reference, and a literal test
function inside a fixture string would register as a real test.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spec_trace.checker import Results, _logical_bullets, analyse, parse_spec_file
from spec_trace.cli import main
from spec_trace.config import Config, Language, find_repo_root
from spec_trace.report import format_json, format_text

from .spec_fixtures import KEYCODE, build_repo, py_test, ref_line, spec_bullet, write_spec

# ------------------------------------------------------- logical bullets


def test_a_blank_line_ends_a_bullet() -> None:
    # Without this, the paragraph below a bullet would be swallowed into it and
    # a keycode in that paragraph would be read as the bullet's own.
    text = "- First bullet.\n\n  Indented paragraph.\n"
    assert _logical_bullets(text) == [(1, "- First bullet.")]


def test_a_new_bullet_ends_the_previous_one() -> None:
    text = "- One.\n  - Nested two.\n"
    assert _logical_bullets(text) == [(1, "- One."), (2, "  - Nested two.")]


def test_an_unindented_line_ends_a_bullet() -> None:
    text = "- One.\n## A heading\n"
    assert _logical_bullets(text) == [(1, "- One.")]


def test_continuation_lines_are_stripped_and_joined_with_one_space() -> None:
    text = "- Start of text\n      heavily indented remainder.\n"
    assert _logical_bullets(text) == [(1, "- Start of text heavily indented remainder.")]


def test_content_with_no_bullets_yields_nothing() -> None:
    assert _logical_bullets("# Heading\n\nJust prose.\n") == []


def test_a_bullet_on_the_last_line_is_captured() -> None:
    # An unterminated final line is the off-by-one the walk loop invites.
    assert _logical_bullets("intro\n- Final bullet.") == [(2, "- Final bullet.")]


def test_a_tab_indented_continuation_is_joined(tmp_path: Path) -> None:
    body = "# x\n\n- A behaviour that wraps\n\tonto a tab-indented line. " + KEYCODE.format(id="tab-id") + "\n"
    points, _ = parse_spec_file(write_spec(tmp_path, body), "x", 100)
    assert [p.test_id for p in points] == ["tab-id"]


# ------------------------------------------------------------ repo root


def test_repo_root_falls_back_to_the_start_directory(tmp_path: Path) -> None:
    # No .git, no pyproject.toml, no spec-trace.toml anywhere above: the walk
    # runs out of parents and must return where it started rather than "/".
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert find_repo_root(nested) == nested.resolve()


def test_a_pyproject_without_the_tool_table_is_not_a_repo_root(tmp_path: Path) -> None:
    # A bare pyproject.toml is not enough: an unrelated Python project in a
    # parent directory must not capture the search.
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "unrelated"\n', encoding="utf-8")
    nested = tmp_path / "a"
    nested.mkdir()
    assert find_repo_root(nested) == nested.resolve()


def test_a_pyproject_with_the_tool_table_is_a_repo_root(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[tool.spec-trace]\nspecs_dir = "docs/specs"\n', encoding="utf-8")
    nested = tmp_path / "a"
    nested.mkdir()
    assert find_repo_root(nested) == tmp_path.resolve()


def test_an_unparseable_pyproject_does_not_stop_the_walk(tmp_path: Path) -> None:
    # Invalid TOML in a parent must be skipped, not raised: the tool has to
    # keep walking up to find the real root.
    (tmp_path / ".git").mkdir()
    middle = tmp_path / "a"
    middle.mkdir()
    (middle / "pyproject.toml").write_text("not = = toml\n", encoding="utf-8")
    assert find_repo_root(middle) == tmp_path.resolve()


# ------------------------------------------------------- comment tokens


def test_comment_tokens_are_de_duplicated_across_languages() -> None:
    # Both built-ins would contribute "#" and "//" separately; the regex needs
    # each token once, or the alternation repeats itself.
    shared = Config(
        languages=(
            Language(name="a", test_globs=("*_a.py",), comment="#", test_function=Config().languages[0].test_function),
            Language(name="b", test_globs=("*_b.py",), comment="#", test_function=Config().languages[0].test_function),
        )
    )
    assert shared.comment_tokens == ("#",)


def test_comment_tokens_keep_their_declaration_order() -> None:
    assert Config().comment_tokens == ("#", "//")


def test_the_reference_regex_matches_every_configured_token() -> None:
    pattern = Config().spec_ref_re()
    assert pattern.search(ref_line("a#one")) is not None
    assert pattern.search(ref_line("a#one", comment="//")) is not None


# --------------------------------------------------------- report render


def test_a_long_over_length_row_is_truncated_in_the_report(tmp_path: Path) -> None:
    # The snippet is capped so one runaway bullet cannot flood the output.
    root = build_repo(tmp_path, {"a.md": spec_bullet("z" * 200, "long-id")})
    out = format_text(analyse(root, Config()))
    assert "..." in out
    assert "z" * 78 not in out


def test_a_row_at_the_snippet_limit_is_not_truncated(tmp_path: Path) -> None:
    behaviour = "y" * 80
    root = build_repo(tmp_path, {"a.md": spec_bullet(behaviour, "edge-id")})
    out = format_text(analyse(root, Config(max_behaviour_length=50)))
    assert behaviour in out
    assert "..." not in out


def test_empty_results_render_as_ok_and_as_valid_json() -> None:
    assert format_text(Results()) == "OK"
    assert json.loads(format_json(Results()))["coverage"] == {}


# ------------------------------------------------------------ json view


def test_json_ignores_the_view_flags(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # --json renders the full result set, so combining it with a view flag must
    # not narrow the payload: a consumer parses one stable shape either way.
    specs = {"a.md": spec_bullet("One.", "covered") + spec_bullet("Two.", "bare")}
    root = build_repo(tmp_path, specs, {"t_test.py": ref_line("a#covered") + py_test("test_x")})

    main(["--root", str(root), "--json"])
    plain = json.loads(capsys.readouterr().out)

    main(["--root", str(root), "--json", "--missing"])
    with_view = json.loads(capsys.readouterr().out)

    assert plain == with_view
    assert set(plain["coverage"]["a"]["points"]) == {"covered", "bare"}


def test_json_still_reports_the_failure_exit_code(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = ref_line("a#ghost") + py_test("test_x")
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "real")}, {"t_test.py": source})
    assert main(["--root", str(root), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["summary"]["failed"] is True
