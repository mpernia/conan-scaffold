# cci-pr Specification

## Purpose

Fork conan-center-index, create a version-add commit, and open a PR following CCI conventions.

## Requirements

### Requirement: gh CLI Detection

The system MUST verify `gh` is installed and authenticated (`gh auth status`) before any PR operation. If missing or unauthenticated, it MUST exit with code 5 and a clear resolution hint.

#### Scenario: gh not installed

- GIVEN `gh` is not in PATH
- WHEN `conan-scaffold pr <dir>` runs
- THEN the system prints "gh CLI required: install from https://cli.github.com" and exits with code 5

#### Scenario: gh authenticated

- GIVEN `gh` is installed and `gh auth status` succeeds
- WHEN the PR command proceeds
- THEN no auth error is raised

### Requirement: Fork Management

The system MUST fork `conan-io/conan-center-index` to the authenticated user via `gh repo fork --remote=false`. If a fork already exists, it MUST use the existing fork.

#### Scenario: New fork

- GIVEN the user has no fork of conan-center-index
- WHEN `pr` runs
- THEN the system creates a fork via `gh repo fork conan-io/conan-center-index --remote=false`

#### Scenario: Fork already exists

- GIVEN the user already has a fork
- WHEN `pr` runs
- THEN the system prints "Using existing fork" and skips fork creation

### Requirement: Branch Naming

The system MUST create a branch named `{recipe_name}/version_{version}` (e.g., `json/version_3.11.3`). If the branch exists locally, it MUST delete and recreate from remote default.

#### Scenario: Branch creation

- GIVEN recipe name `fmt` and version `10.1.1`
- WHEN the system creates the PR branch
- THEN the branch is named `fmt/version_10.1.1`

### Requirement: Commit Message Convention

The system MUST commit with the CCI standard format: `{recipe_name}: add version {version}` (e.g., `fmt: add version 10.1.1`). The commit MUST include ALL scaffold files in the `recipes/{name}/` directory.

#### Scenario: Standard commit

- GIVEN recipe `spdlog` version `1.12.0`
- WHEN the system commits
- THEN the commit message is `spdlog: add version 1.12.0`

### Requirement: PR Description Template

The system MUST generate a PR body including: recipe name, version, source URL, a checklist of CCI submission requirements (sources verified, license matches SPDX, test package compiles), and a link to the recipe diff.

#### Scenario: PR created

- GIVEN all checks pass and `gh pr create` succeeds
- WHEN the PR opens
- THEN the system prints the PR URL and exits 0

### Requirement: Dry-Run Mode

The system MUST support `--dry-run` to show all actions (fork, branch name, commit message, files staged) without executing any remote push or PR creation.

#### Scenario: Dry run output

- GIVEN `--dry-run` is set
- WHEN `conan-scaffold pr <dir> --dry-run` runs
- THEN the system prints planned actions and exits 0 without forking, committing, or pushing
