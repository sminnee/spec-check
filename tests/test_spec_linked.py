"""The test suite, carrying the spec cross-references for this project.

Fixtures are built by ``spec_fixtures`` rather than written as literals, so
this file contains no reference-shaped or test-function-shaped text for the
checker to misread. That keeps the repo scannable with no ``exclude_files``
entries: every marker here is a real cross-reference, and every test function
is a real test.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spec_trace.checker import SpecRef, analyse, find_spec_files, find_test_files, parse_spec_file, suggest_id
from spec_trace.cli import main
from spec_trace.config import Config, ConfigError, find_repo_root, load_config
from spec_trace.init_cmd import MARKER_END, MARKER_START, init_repo, splice
from spec_trace.report import format_json, format_text

from .spec_fixtures import (
    KEYCODE,
    build_repo,
    py_test,
    ref_line,
    spec_bullet,
    ts_test,
    write_spec,
)

# ---------------------------------------------------------------- parsing


# SPEC: checker/parsing#spec-files-markdown
# SPEC: checker/parsing#spec-files-skip-readme
# SPEC: checker/parsing#spec-files-path
def test_finds_markdown_specs_and_skips_readme(tmp_path: Path) -> None:
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "id-a"), "README.md": "# readme\n"})
    found = find_spec_files(root, Config())
    assert [p.name for p in found] == ["a.md"]
    results = analyse(root, Config())
    assert [p.spec_path for p in results.spec_points] == ["a"]


# SPEC: checker/parsing#point-bullet-keycode
# SPEC: checker/parsing#point-prose-ignored
def test_only_bullets_with_keycodes_are_spec_points(tmp_path: Path) -> None:
    body = "# x\n\n- Plain prose bullet.\n" + spec_bullet("Real behaviour.", "real-id")
    points, _ = parse_spec_file(write_spec(tmp_path, body), "x", 100)
    assert [p.test_id for p in points] == ["real-id"]


# SPEC: checker/parsing#point-nested
def test_nested_bullet_is_a_spec_point(tmp_path: Path) -> None:
    body = "# x\n" + spec_bullet("Parent.", "parent-id") + spec_bullet("Child.", "child-id", indent=2)
    points, _ = parse_spec_file(write_spec(tmp_path, body), "x", 100)
    assert [p.test_id for p in points] == ["parent-id", "child-id"]


# SPEC: checker/parsing#point-table-ignored
def test_table_row_is_not_a_spec_point(tmp_path: Path) -> None:
    body = "# x\n\n| Behaviour | ID |\n| --- | --- |\n| Thing | " + KEYCODE.format(id="in-table") + " |\n"
    points, _ = parse_spec_file(write_spec(tmp_path, body), "x", 100)
    assert points == []


# SPEC: checker/parsing#point-checkbox-ignored
def test_checkbox_bullet_is_not_a_spec_point(tmp_path: Path) -> None:
    body = "# x\n\n- [ ] A todo item\n" + spec_bullet("Real.", "real-id")
    points, _ = parse_spec_file(write_spec(tmp_path, body), "x", 100)
    assert [p.test_id for p in points] == ["real-id"]


# SPEC: checker/parsing#point-inline-code
def test_behaviour_may_contain_inline_code(tmp_path: Path) -> None:
    points, _ = parse_spec_file(write_spec(tmp_path, spec_bullet("Uses `code` inline.", "code-id")), "x", 100)
    assert [p.test_id for p in points] == ["code-id"]


# SPEC: checker/parsing#point-unwrap-continuation
# SPEC: checker/parsing#point-unwrap-line
def test_wrapped_bullet_is_joined_before_matching(tmp_path: Path) -> None:
    body = "# x\n\n- A behaviour that wraps over\n  two lines. " + KEYCODE.format(id="wrapped-id") + "\n"
    points, _ = parse_spec_file(write_spec(tmp_path, body), "x", 100)
    assert [(p.test_id, p.line) for p in points] == [("wrapped-id", 3)]


# SPEC: checker/parsing#point-unwrap-length
def test_wrapped_length_is_measured_on_joined_text(tmp_path: Path) -> None:
    body = "# x\n\n- " + "a" * 60 + "\n  " + "b" * 50 + " " + KEYCODE.format(id="joined-id") + "\n"
    _, over_long = parse_spec_file(write_spec(tmp_path, body), "x", 100)
    assert over_long[0].length == 111


# SPEC: checker/parsing#length-over-limit
# SPEC: checker/parsing#length-at-limit
def test_length_limit_boundary(tmp_path: Path) -> None:
    _, over = parse_spec_file(write_spec(tmp_path, spec_bullet("a" * 101, "long-id")), "x", 100)
    _, at = parse_spec_file(write_spec(tmp_path, spec_bullet("a" * 100, "edge-id")), "x", 100)
    assert len(over) == 1 and over[0].length == 101
    assert at == []


# SPEC: checker/parsing#length-excludes-keycode
def test_keycode_does_not_count_toward_length(tmp_path: Path) -> None:
    body = spec_bullet("a" * 100, "an-extremely-long-keycode-name-here")
    _, over_long = parse_spec_file(write_spec(tmp_path, body), "x", 100)
    assert over_long == []


# SPEC: checker/parsing#length-configurable
def test_length_limit_comes_from_config(tmp_path: Path) -> None:
    _, over_long = parse_spec_file(write_spec(tmp_path, spec_bullet("a" * 30, "id-a")), "x", 20)
    assert len(over_long) == 1


# SPEC: checker/parsing#ref-attaches-to-next-test
# SPEC: checker/parsing#ref-multiple-per-test
def test_refs_attach_to_the_following_test(tmp_path: Path) -> None:
    source = ref_line("a#one") + ref_line("a#two") + py_test("test_thing")
    root = build_repo(
        tmp_path, {"a.md": spec_bullet("One.", "one") + spec_bullet("Two.", "two")}, {"t_test.py": source}
    )
    results = analyse(root, Config())
    assert {r.test_id for r in results.spec_refs} == {"one", "two"}
    assert {r.test_name for r in results.spec_refs} == {"test_thing"}


# SPEC: checker/parsing#ref-unspecified-test
def test_test_without_a_ref_is_unspecified(tmp_path: Path) -> None:
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "one")}, {"t_test.py": py_test("test_alone")})
    results = analyse(root, Config())
    assert [t.test_name for t in results.unspecified_tests] == ["test_alone"]


# SPEC: checker/parsing#ref-trailing
def test_trailing_ref_is_still_a_reference(tmp_path: Path) -> None:
    source = py_test("test_a") + "\n" + ref_line("a#one")
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "one")}, {"t_test.py": source})
    results = analyse(root, Config())
    assert [r.test_id for r in results.spec_refs] == ["one"]


# SPEC: checker/parsing#ref-requires-hash
# SPEC: checker/parsing#ref-malformed-reported
# SPEC: checker/gate#gate-malformed-ref
def test_ref_without_hash_is_reported_as_malformed(tmp_path: Path) -> None:
    source = ref_line("checker/gate") + py_test("test_x")
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "one")}, {"t_test.py": source})
    results = analyse(root, Config())
    # It resolves to no keycode, so it is not a reference...
    assert results.spec_refs == []
    # ...and it is surfaced rather than dropped, so the author learns of the typo.
    assert [(r.token, r.line) for r in results.malformed_refs] == [("checker/gate", 1)]
    assert results.failed
    assert main(["--root", str(root)]) == 1


# SPEC: checker/parsing#ref-comment-syntax
# SPEC: checker/parsing#test-files-glob
def test_typescript_uses_its_own_comment_and_glob(tmp_path: Path) -> None:
    source = ref_line("a#one", comment="//") + ts_test("does a thing")
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "one")}, {"t.test.ts": source})
    results = analyse(root, Config())
    assert [(r.test_id, r.test_name) for r in results.spec_refs] == [("one", "does a thing")]


# SPEC: checker/parsing#test-files-exclude-dirs
def test_excluded_directories_are_not_searched(tmp_path: Path) -> None:
    root = build_repo(
        tmp_path,
        {"a.md": spec_bullet("One.", "one")},
        {"node_modules/p/t_test.py": ref_line("a#bogus") + py_test("test_x")},
    )
    assert find_test_files(root, Config()) == []
    assert analyse(root, Config()).orphaned_refs == []


# ------------------------------------------------------------------- gate


# SPEC: checker/gate#gate-orphaned-ref
# SPEC: checker/gate#gate-exit-code
def test_orphaned_reference_fails_the_gate(tmp_path: Path) -> None:
    source = ref_line("a#nonexistent") + py_test("test_x")
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "real")}, {"t_test.py": source})
    results = analyse(root, Config())
    assert [r.test_id for r in results.orphaned_refs] == ["nonexistent"]
    assert results.failed
    assert main(["--root", str(root)]) == 1


# SPEC: checker/gate#gate-duplicate-id
# SPEC: checker/gate#gate-duplicate-scope
def test_duplicate_ids_are_scoped_to_one_file(tmp_path: Path) -> None:
    same_file = build_repo(tmp_path / "a", {"a.md": spec_bullet("One.", "dup") + spec_bullet("Two.", "dup")})
    assert [p.test_id for p in analyse(same_file, Config()).duplicate_ids] == ["dup"]

    across = build_repo(tmp_path / "b", {"a.md": spec_bullet("One.", "same"), "b.md": spec_bullet("Two.", "same")})
    assert analyse(across, Config()).duplicate_ids == []


# SPEC: checker/gate#gate-over-long
def test_over_long_bullet_fails_the_gate(tmp_path: Path) -> None:
    root = build_repo(tmp_path, {"a.md": spec_bullet("a" * 120, "long-id")})
    assert analyse(root, Config()).failed


# SPEC: checker/gate#gate-untested-advisory
# SPEC: checker/gate#coverage-untested
def test_untested_spec_point_is_advisory(tmp_path: Path) -> None:
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "lonely")})
    results = analyse(root, Config())
    assert [p.test_id for p in results.untested_specs] == ["lonely"]
    assert not results.failed
    assert main(["--root", str(root)]) == 0


# SPEC: checker/gate#coverage-tested
# SPEC: checker/gate#coverage-test-types
def test_cited_spec_point_is_tested(tmp_path: Path) -> None:
    source = ref_line("a#real") + py_test("test_x")
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "real")}, {"t_test.py": source})
    results = analyse(root, Config())
    assert results.untested_specs == []
    assert results.tested_types["a#real"] == {"python"}


# SPEC: checker/gate#coverage-type-from-config
def test_test_type_label_comes_from_config(tmp_path: Path) -> None:
    source = ref_line("a#real") + py_test("test_x")
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "real")}, {"integration-tests/t_test.py": source})
    config = Config(test_types=(("integration-tests/", "e2e"),))
    assert analyse(root, config).tested_types["a#real"] == {"e2e"}


# SPEC: checker/gate#filter-limits-report
# SPEC: checker/gate#filter-detects-orphans
# SPEC: checker/gate#filter-scopes-orphans
def test_path_filter_narrows_reporting_but_not_orphan_detection(tmp_path: Path) -> None:
    specs = {"one/a.md": spec_bullet("A.", "a-id"), "two/b.md": spec_bullet("B.", "b-id")}
    root = build_repo(tmp_path, specs, {"t_test.py": ref_line("one/a#typo") + py_test("test_x")})

    filtered = analyse(root, Config(), path_filter="one/")
    assert [p.test_id for p in filtered.spec_points] == ["a-id"]
    assert [r.test_id for r in filtered.orphaned_refs] == ["typo"]

    out_of_scope = analyse(root, Config(), path_filter="two/")
    assert out_of_scope.orphaned_refs == []


# SPEC: checker/gate#filter-keeps-malformed
def test_a_filter_does_not_scope_malformed_refs(tmp_path: Path) -> None:
    specs = {"one/a.md": spec_bullet("A.", "a-id"), "two/b.md": spec_bullet("B.", "b-id")}
    source = ref_line("one/a") + py_test("test_x")
    root = build_repo(tmp_path, specs, {"t_test.py": source})
    # The token names no keycode, so there is no spec path to compare against
    # the filter: it is reported under any filter, including an unrelated one.
    assert [r.token for r in analyse(root, Config(), path_filter="two/").malformed_refs] == ["one/a"]


# SPEC: checker/gate#suggest-close-match
def test_mistyped_id_gets_a_suggestion(tmp_path: Path) -> None:
    source = ref_line("q#date-filter-rnage") + py_test("test_x")
    root = build_repo(tmp_path, {"q.md": spec_bullet("Filter.", "date-filter-range")}, {"t_test.py": source})
    assert analyse(root, Config()).orphaned_refs[0].suggestion == "q#date-filter-range"


# SPEC: checker/gate#suggest-no-match
def test_unrelated_id_gets_no_suggestion() -> None:
    ref = SpecRef(file_path="t.py", spec_path="q", test_id="zzzzzzzzz", line=1)
    assert suggest_id(ref, ["q#date-filter-range"]) is None


# ---------------------------------------------------------- configuration


# SPEC: cli/configuration#config-defaults
# SPEC: cli/configuration#language-builtins
def test_defaults_apply_without_a_config_file(tmp_path: Path) -> None:
    config = load_config(tmp_path)
    assert config.specs_dir == "docs/specs"
    assert config.max_behaviour_length == 100
    assert [lang.name for lang in config.languages] == ["python", "typescript"]


# SPEC: cli/configuration#config-pyproject
# SPEC: cli/configuration#setting-specs-dir
# SPEC: cli/configuration#setting-max-length
def test_pyproject_table_is_read(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[tool.spec-trace]\nspecs_dir = "spec"\nmax_behaviour_length = 80\n', encoding="utf-8"
    )
    config = load_config(tmp_path)
    assert (config.specs_dir, config.max_behaviour_length) == ("spec", 80)


# SPEC: cli/configuration#config-absent-table
def test_pyproject_without_table_yields_defaults(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    assert load_config(tmp_path).specs_dir == "docs/specs"


# SPEC: cli/configuration#config-standalone
# SPEC: cli/configuration#config-precedence
# SPEC: cli/configuration#config-flat-or-nested
def test_standalone_config_wins_and_accepts_either_shape(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[tool.spec-trace]\nspecs_dir = "from-pyproject"\n', encoding="utf-8")
    (tmp_path / "spec-trace.toml").write_text('specs_dir = "flat"\n', encoding="utf-8")
    assert load_config(tmp_path).specs_dir == "flat"

    (tmp_path / "spec-trace.toml").write_text('[tool.spec-trace]\nspecs_dir = "nested"\n', encoding="utf-8")
    assert load_config(tmp_path).specs_dir == "nested"


# SPEC: cli/configuration#setting-specs-dir
def test_specs_dir_setting_moves_where_specs_are_read_from(tmp_path: Path) -> None:
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "id-a")}, specs_dir="spec")
    assert [p.test_id for p in analyse(root, Config(specs_dir="spec")).spec_points] == ["id-a"]
    # The default location is now empty, so nothing is found there.
    assert analyse(root, Config()).spec_points == []


# SPEC: cli/configuration#setting-exclude-dirs
def test_exclude_dirs_is_configurable(tmp_path: Path) -> None:
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "one")}, {"vendor/t_test.py": py_test("test_x")})
    assert find_test_files(root, Config(exclude_dirs=frozenset({"vendor"}))) == []


# SPEC: cli/configuration#setting-exclude-files
def test_exclude_files_globs_match_the_repo_relative_path(tmp_path: Path) -> None:
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "one")}, {"tests/fixtures_test.py": py_test("test_x")})
    # A bare file name does not match: fnmatch runs against "tests/fixtures_test.py".
    assert find_test_files(root, Config(exclude_files=("fixtures_test.py",))) == [root / "tests/fixtures_test.py"]
    # The repo-relative path does match, either spelled out or via a wildcard.
    assert find_test_files(root, Config(exclude_files=("tests/fixtures_test.py",))) == []
    assert find_test_files(root, Config(exclude_files=("*/fixtures_test.py",))) == []


# SPEC: cli/configuration#setting-test-types
# SPEC: cli/configuration#setting-test-types-longest
def test_longest_test_type_prefix_wins(tmp_path: Path) -> None:
    (tmp_path / "spec-trace.toml").write_text(
        '[test_types]\n"tests/" = "unit"\n"tests/e2e/" = "e2e"\n', encoding="utf-8"
    )
    config = load_config(tmp_path)
    assert config.test_type_for("tests/e2e/a_test.py") == "e2e"
    assert config.test_type_for("tests/a_test.py") == "unit"


# SPEC: cli/configuration#language-override
# SPEC: cli/configuration#language-glob-list
def test_configured_languages_replace_the_builtins(tmp_path: Path) -> None:
    (tmp_path / "spec-trace.toml").write_text(
        """
[[languages]]
name = "php"
test_glob = ["*Test.php", "*TestCase.php"]
comment = "//"
test_function = 'function\\s+(test\\w+)'
""",
        encoding="utf-8",
    )
    config = load_config(tmp_path)
    assert [lang.name for lang in config.languages] == ["php"]
    assert config.language_for("ThingTest.php") is not None
    assert config.language_for("ThingTestCase.php") is not None
    assert config.language_for("thing_test.py") is None


# SPEC: cli/configuration#error-bad-toml
# SPEC: cli/configuration#error-bad-max-length
def test_malformed_config_is_reported(tmp_path: Path) -> None:
    (tmp_path / "spec-trace.toml").write_text("not = = toml\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="invalid TOML"):
        load_config(tmp_path)

    (tmp_path / "spec-trace.toml").write_text("max_behaviour_length = 0\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="positive integer"):
        load_config(tmp_path)


# SPEC: cli/configuration#error-bad-regex
# SPEC: cli/configuration#error-no-capture-group
def test_bad_language_regex_is_reported(tmp_path: Path) -> None:
    base = '[[languages]]\nname = "x"\ntest_glob = "*_test.py"\ncomment = "#"\n'
    (tmp_path / "spec-trace.toml").write_text(base + "test_function = '([unclosed'\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="not a valid regex"):
        load_config(tmp_path)

    (tmp_path / "spec-trace.toml").write_text(base + "test_function = 'def test'\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="capture group"):
        load_config(tmp_path)


# SPEC: cli/configuration#error-exit-code
def test_config_error_exits_with_usage_code(tmp_path: Path) -> None:
    (tmp_path / "docs" / "specs").mkdir(parents=True)
    (tmp_path / "spec-trace.toml").write_text("max_behaviour_length = -1\n", encoding="utf-8")
    assert main(["--root", str(tmp_path)]) == 2


# SPEC: cli/configuration#error-exit-code
def test_missing_specs_dir_is_a_usage_error_not_a_pass(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # Exiting 0 here would let a misconfigured repo look like a passing gate.
    assert main(["--root", str(tmp_path)]) == 2
    assert "no specs directory" in capsys.readouterr().err


# SPEC: cli/configuration#root-discovery
def test_repo_root_is_found_by_walking_up(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert find_repo_root(nested) == tmp_path.resolve()


# SPEC: cli/configuration#root-override
def test_root_flag_overrides_discovery(tmp_path: Path) -> None:
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "one")})
    assert main(["--root", str(root)]) == 0


# SPEC: checker/gate#filter-limits-report
def test_path_filter_is_accepted_as_a_positional_argument(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The subcommands must not claim the positional argument: `spec-trace
    # warehouse/` has to read as a path filter, not an unknown command.
    specs = {"one/a.md": spec_bullet("A.", "a-id"), "two/b.md": spec_bullet("B.", "b-id")}
    root = build_repo(tmp_path, specs)
    monkeypatch.chdir(root)

    assert main(["one/", "--missing"]) == 0
    out = capsys.readouterr().out
    assert "a-id" in out
    assert "b-id" not in out


# ----------------------------------------------------------------- output


# SPEC: cli/output#default-ok
# SPEC: cli/output#default-warnings-quiet
def test_clean_and_advisory_only_runs_print_ok(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "lonely")})
    assert main(["--root", str(root)]) == 0
    assert capsys.readouterr().out.strip() == "OK"


# SPEC: cli/output#default-error-sections
# SPEC: cli/output#default-states-fix
# SPEC: cli/output#default-fail-line
# SPEC: cli/output#default-points-at-docs
def test_failure_output_explains_and_points_at_docs(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = ref_line("a#wrong") + py_test("test_x")
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "real")}, {"t_test.py": source})
    assert main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "ERROR:" in out
    assert "Fix the ID, or add the spec point." in out
    assert "FAIL:" in out
    assert "spec-trace docs" in out


# SPEC: cli/output#warn-sections
# SPEC: cli/output#warn-never-fails
def test_warn_shows_advisory_sections_without_failing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "lonely")})
    assert main(["--root", str(root), "--warn"]) == 0
    out = capsys.readouterr().out
    assert "WARN:" in out
    assert "Summary:" in out


# SPEC: cli/output#warn-unspecified-detail
def test_warn_unspecified_lists_each_test(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "one")}, {"t_test.py": py_test("test_alone")})
    main(["--root", str(root), "--warn-unspecified"])
    assert "test_alone" in capsys.readouterr().out


# SPEC: cli/output#view-ok
# SPEC: cli/output#view-missing
def test_coverage_views(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = ref_line("a#covered") + py_test("test_x")
    specs = {"a.md": spec_bullet("One.", "covered") + spec_bullet("Two.", "bare")}
    root = build_repo(tmp_path, specs, {"t_test.py": source})

    main(["--root", str(root), "--ok"])
    ok_out = capsys.readouterr().out
    assert "covered" in ok_out and "bare" not in ok_out

    main(["--root", str(root), "--missing"])
    missing_out = capsys.readouterr().out
    assert "bare" in missing_out and "MISSING" in missing_out


# SPEC: cli/output#view-orphan
def test_orphan_view(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = ref_line("a#ghost") + py_test("test_x")
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "real")}, {"t_test.py": source})
    main(["--root", str(root), "--orphan"])
    assert "Orphaned Test References" in capsys.readouterr().out


# SPEC: cli/output#view-orphan-malformed
def test_orphan_view_names_malformed_references(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # A malformed ref fails the gate, so --orphan is the view a user reaches
    # for. Reporting only orphans would say nothing is wrong while exiting 1.
    source = ref_line("a") + py_test("test_x")
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "real")}, {"t_test.py": source})
    assert main(["--root", str(root), "--orphan"]) == 1
    out = capsys.readouterr().out
    assert "Malformed Test References" in out
    assert "a (line 1)" in out


# SPEC: cli/output#json-full-results
# SPEC: cli/output#json-summary-failed
# SPEC: cli/output#json-coverage
def test_json_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = ref_line("a#real") + py_test("test_x")
    root = build_repo(tmp_path, {"a.md": spec_bullet("One.", "real")}, {"t_test.py": source})
    main(["--root", str(root), "--json"])
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["total_spec_points"] == 1
    assert data["summary"]["failed"] is False
    assert data["coverage"]["a"] == {"total": 1, "tested": 1, "points": {"real": {"tested": True, "types": ["python"]}}}


# SPEC: cli/output#help-shows-format
# SPEC: cli/output#help-states-gate
def test_help_teaches_the_convention(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["--help"])
    out = capsys.readouterr().out
    assert "the convention:" in out
    assert "the gate fails on:" in out


# SPEC: cli/output#docs-prints-convention
# SPEC: cli/output#docs-versioned-with-tool
def test_docs_prints_the_bundled_convention(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["docs"]) == 0
    out = capsys.readouterr().out
    assert "The spec-trace convention" in out
    assert "What the gate fails on" in out


# ------------------------------------------------------------------- init


# SPEC: cli/init#init-specs-readme
# SPEC: cli/init#init-skill
# SPEC: cli/init#init-agents-section
# SPEC: cli/init#example-opt-in
def test_init_scaffolds_specs_and_instructions(tmp_path: Path) -> None:
    init_repo(tmp_path, Config())
    assert (tmp_path / "docs" / "specs" / "README.md").is_file()
    assert (tmp_path / ".claude" / "skills" / "specs" / "SKILL.md").is_file()
    assert (tmp_path / "AGENTS.md").is_file()
    assert not (tmp_path / "docs" / "specs" / "example" / "behaviour.md").exists()


# SPEC: cli/init#init-scaffold-passes
def test_scaffolded_repo_passes_the_gate(tmp_path: Path) -> None:
    init_repo(tmp_path, Config())
    assert main(["--root", str(tmp_path)]) == 0
    # Coverage is advisory, so the gate above passes either way. This is the
    # separate guarantee that a first `--warn` run reports nothing.
    assert analyse(tmp_path, Config()).untested_specs == []


# SPEC: cli/init#example-writes-starter-spec
def test_example_flag_writes_the_starter_spec(tmp_path: Path) -> None:
    # Driven through main() rather than init_repo(): the flag is the surface a
    # user reaches, so the argparse wiring is part of what these two assert.
    assert main(["init", "--example", "--root", str(tmp_path)]) == 0
    assert (tmp_path / "docs" / "specs" / "example" / "behaviour.md").is_file()


# SPEC: cli/init#example-not-overwritten
def test_update_never_rewrites_a_starter_spec(tmp_path: Path) -> None:
    # The starter spec exists to be replaced, so it is the user's from the
    # first write, exactly like the specs README.
    init_repo(tmp_path, Config(), example=True)
    starter = tmp_path / "docs" / "specs" / "example" / "behaviour.md"
    starter.write_text("my real spec\n", encoding="utf-8")

    result = init_repo(tmp_path, Config(), update=True, example=True)
    assert starter.read_text() == "my real spec\n"
    assert "docs/specs/example/behaviour.md" in result.seeded


# SPEC: cli/init#skill-only-writes-skill
def test_skill_only_writes_only_the_skill(tmp_path: Path) -> None:
    assert main(["init", "--skill-only", "--root", str(tmp_path)]) == 0
    assert (tmp_path / ".claude" / "skills" / "specs" / "SKILL.md").is_file()
    assert not (tmp_path / "docs" / "specs").exists()
    assert not (tmp_path / "AGENTS.md").exists()


# SPEC: cli/init#scope-flags-exclusive
def test_contradictory_scope_flags_are_rejected(tmp_path: Path) -> None:
    # Silently dropping the narrower flag would report success for a file it
    # never wrote.
    with pytest.raises(SystemExit):
        main(["init", "--skill-only", "--example", "--root", str(tmp_path)])


# SPEC: cli/init#init-substitutes-config
def test_templates_use_the_configured_specs_dir(tmp_path: Path) -> None:
    init_repo(tmp_path, Config(specs_dir="spec"))
    text = (tmp_path / ".claude" / "skills" / "specs" / "SKILL.md").read_text()
    assert "spec/" in text
    assert "{{SPECS_DIR}}" not in text


# SPEC: cli/init#update-preserves-existing
# SPEC: cli/init#readme-not-overwritten
# SPEC: cli/init#readme-reported-as-yours
def test_init_never_rewrites_the_specs_readme(tmp_path: Path) -> None:
    init_repo(tmp_path, Config())
    readme = tmp_path / "docs" / "specs" / "README.md"
    readme.write_text("hand written\n", encoding="utf-8")

    init_repo(tmp_path, Config())
    assert readme.read_text() == "hand written\n"

    result = init_repo(tmp_path, Config(), update=True)
    assert readme.read_text() == "hand written\n"
    assert "docs/specs/README.md" in result.seeded


# SPEC: cli/init#update-rewrites
def test_update_rewrites_the_generated_skill(tmp_path: Path) -> None:
    init_repo(tmp_path, Config())
    skill = tmp_path / ".claude" / "skills" / "specs" / "SKILL.md"
    skill.write_text("stale\n", encoding="utf-8")

    result = init_repo(tmp_path, Config(), update=True)
    # Assert the real content is back, not merely that the stale text went: a
    # truncating write would satisfy an inequality check.
    assert "spec-trace docs" in skill.read_text()
    assert ".claude/skills/specs/SKILL.md" in result.updated


# SPEC: cli/init#update-markers
# SPEC: cli/init#update-appends-to-existing
# SPEC: cli/init#update-splices-region
def test_agents_section_is_spliced_between_markers(tmp_path: Path) -> None:
    agents = tmp_path / "AGENTS.md"
    agents.write_text("# Mine\n\nBefore.\n", encoding="utf-8")
    init_repo(tmp_path, Config())
    assert MARKER_START in agents.read_text() and MARKER_END in agents.read_text()

    agents.write_text(agents.read_text() + "\nAfter.\n", encoding="utf-8")
    init_repo(tmp_path, Config(), update=True)
    text = agents.read_text()
    assert "Before." in text and "After." in text
    assert text.count(MARKER_START) == 1


# SPEC: cli/init#update-splices-region
def test_splice_replaces_only_the_marked_region() -> None:
    existing = f"top\n{MARKER_START}\nold\n{MARKER_END}\nbottom\n"
    out = splice(existing, "new")
    assert out is not None
    assert "new" in out and "old" not in out
    assert "top" in out and "bottom" in out
    assert splice("no markers here\n", "new") is None


# SPEC: cli/init#global-version-independent
# SPEC: cli/init#global-conditional-trigger
def test_global_skill_defers_to_the_docs_command() -> None:
    from spec_trace.init_cmd import read_template

    body = read_template("global_skill.md")
    assert "spec-trace docs" in body
    assert "no specs directory" in body


# SPEC: cli/init#global-installs-skill
# SPEC: cli/init#global-overlap-reported
def test_global_install_and_overlap_detection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from spec_trace import init_cmd

    fake_global = tmp_path / "home" / ".claude" / "skills" / "spec-trace"
    monkeypatch.setattr(init_cmd, "global_skill_dir", lambda: fake_global)
    result = init_cmd.init_global()
    assert (fake_global / "SKILL.md").is_file()
    assert result.created

    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo, Config())
    assert init_cmd.detect_overlap(repo) is not None


# SPEC: checker/gate#gate-exit-code
def test_report_helpers_render_without_a_repo() -> None:
    from spec_trace.checker import Results

    assert format_text(Results()) == "OK"
    data = json.loads(format_json(Results()))
    assert data["summary"]["failed"] is False
    assert data["coverage"] == {}
