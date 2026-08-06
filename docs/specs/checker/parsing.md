# checker/parsing

> Reads spec files and test files. Spec points come from markdown bullets that end in a keycode;
> spec references come from `SPEC:` comments above test functions.

## Finding spec files

Spec files are the markdown files under the configured specs directory. The landing page is not
a spec file, because it describes the app rather than a component's behaviour.

- Spec files are the `.md` files under the configured specs directory. `[spec-files-markdown]`
- `README.md` is not treated as a spec file. `[spec-files-skip-readme]`
- A spec path is the file path under the specs directory, without `.md`. `[spec-files-path]`

## Reading spec points

A spec point is a bullet whose behaviour text is followed by a trailing keycode. Bullets without
a keycode are prose and are ignored, which lets a spec file mix explanation with spec points.

- A bullet ending in a `` `[kebab-id]` `` keycode is a spec point. `[point-bullet-keycode]`
- A bullet with no trailing keycode is ignored. `[point-prose-ignored]`
- A nested bullet is its own spec point. `[point-nested]`
- A table row is not a spec point. `[point-table-ignored]`
- A checkbox bullet is not a spec point. `[point-checkbox-ignored]`
- Behaviour text may contain inline code without breaking the parse. `[point-inline-code]`

Markdown formatters re-flow long bullets across several lines, which moves the keycode off the
first line. Continuation lines are joined back into one logical bullet before matching, so the
keycode is found wherever the formatter put it.

- Wrapped bullets are joined before the keycode is matched. `[point-unwrap-continuation]`
- A wrapped spec point reports the line the bullet starts on. `[point-unwrap-line]`
- Behaviour length is measured on the joined text. `[point-unwrap-length]`

## Behaviour length

- Behaviour text longer than the configured limit is reported. `[length-over-limit]`
- Behaviour text exactly at the limit is accepted. `[length-at-limit]`
- The keycode and list marker do not count toward the length. `[length-excludes-keycode]`
- The limit comes from config. `[length-configurable]`

## Reading test references

A `SPEC:` comment attaches to the next test function below it. This is a loose heuristic rather
than a parse of the language, which is enough for a lint.

- A `SPEC:` comment attaches to the next test function. `[ref-attaches-to-next-test]`
- Several `SPEC:` comments can attach to one test. `[ref-multiple-per-test]`
- A test function with no preceding `SPEC:` comment is unspecified. `[ref-unspecified-test]`
- A `SPEC:` comment with no test function after it is still a reference. `[ref-trailing]`
- A `SPEC:` token without `#` names no keycode, so it is not a reference. `[ref-requires-hash]`
- A `SPEC:` token without `#` is reported as a malformed reference. `[ref-malformed-reported]`
- Comment syntax comes from the language config. `[ref-comment-syntax]`

## Finding test files

- Test files are those matching a configured language's test globs. `[test-files-glob]`
- Directories in the exclude list are not searched. `[test-files-exclude-dirs]`
