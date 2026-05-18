# Delta for cci-pr

## MODIFIED Requirements

### Requirement: PR Description Template

The system MUST generate a PR body using Jinja2. If `--pr-template <path>` is provided, it MUST render that template with recipe context. If absent or on render error, it MUST fall back to the built-in default, which includes: recipe name, version, source URL, a checklist of CCI submission requirements (sources verified, license matches SPDX, test package compiles), and a link to the recipe diff.
(Previously: Hardcoded `build_pr_body()` with no template support. Now uses Jinja2 rendering with --pr-template flag and fallback.)

#### Scenario: Custom template rendered

- GIVEN a custom template `pr.md.j2` with `# {{ name }} {{ version }}`
- WHEN `conan-scaffold pr <dir> --pr-template pr.md.j2` runs
- THEN the PR body starts with `# {name} {version}`

#### Scenario: Default template unchanged

- GIVEN no `--pr-template` flag
- WHEN the PR opens
- THEN the body matches the existing hardcoded `build_pr_body()` format exactly

#### Scenario: Template not found falls back

- GIVEN `--pr-template missing.md`
- WHEN the file does not exist
- THEN the system prints a warning and renders the built-in default

## ADDED Requirements

### Requirement: --pr-template CLI Flag

The `pr` command MUST accept `--pr-template <path>` pointing to a Jinja2 template file. The system MUST search in this order: explicit path, `{recipe_dir}/.conan-scaffold/pr.md.j2`, `~/.config/conan-scaffold/pr.md.j2`, then built-in default.

#### Scenario: Config directory template

- GIVEN a template at `~/.config/conan-scaffold/pr.md.j2` and no `--pr-template` flag
- WHEN `pr` runs
- THEN the system loads the template from the config directory

### Requirement: Template Variables

Templates MUST receive: `name`, `version`, `url`, `github_user`, `branch`, `diff_url`, `skip_checks` (list).

#### Scenario: Template uses branch variable

- GIVEN a template with `Branch: {{ branch }}`
- WHEN rendered
- THEN `branch` resolves to `{name}/version_{version}`
