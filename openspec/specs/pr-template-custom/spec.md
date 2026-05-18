# pr-template-custom Specification

## Purpose

Allow users to provide a custom Jinja2 template for the PR body via `--pr-template`, with a defined search order and graceful fallback on errors.

## Requirements

### Requirement: --pr-template CLI Flag

The `pr` command MUST accept `--pr-template <path>` pointing to a Jinja2 template file. If absent, the built-in default template MUST produce the same output as the current hardcoded `build_pr_body()`.

#### Scenario: Default template matches existing

- GIVEN the user runs `conan-scaffold pr <dir>` without `--pr-template`
- WHEN the PR body is generated
- THEN the output matches the current hardcoded `build_pr_body()` output exactly

#### Scenario: Custom template rendered

- GIVEN a custom template file at `/tmp/ccipr.md.j2` with `# Add {{ library_name }} version {{ version }}`
- WHEN the user runs `conan-scaffold pr <dir> --pr-template /tmp/ccipr.md.j2`
- THEN the PR body equals `# Add {library_name} version {version}` rendered with recipe context

### Requirement: Template Search Order

The system MUST search for `--pr-template` in this order: (1) explicit path if provided, (2) `./conan-scaffold-pr-template.md` (project-level, CWD), (3) `~/.config/conan-scaffold/pr_template.md` (user config), (4) built-in default. The first found wins.

#### Scenario: Config directory template

- GIVEN a template at `~/.config/conan-scaffold/pr_template.md`
- WHEN `--pr-template` is not provided
- THEN the system loads it from the config directory

### Requirement: Template Variables

Templates MUST receive these variables: `library_name`, `version`, `description`, `homepage`, `license`, `topics`, `build_system`, `recipe_diff_url`, `github_user`, `branch`.

#### Scenario: Template uses recipe_diff_url

- GIVEN a template referencing `{{ recipe_diff_url }}`
- WHEN rendered
- THEN `recipe_diff_url` resolves to the full compare URL

### Requirement: Graceful Fallback

If the custom template file is not found, contains Jinja2 syntax errors, or fails to render, the system MUST fall back to the built-in default and print a warning.

#### Scenario: Template file not found

- GIVEN `--pr-template nonexistent.md`
- WHEN the system tries to load it
- THEN it prints a warning and falls back to the built-in default

#### Scenario: Template render error

- GIVEN a template with `{{ invalid_syntax`
- WHEN rendering is attempted
- THEN the system prints a warning and falls back to the built-in default
