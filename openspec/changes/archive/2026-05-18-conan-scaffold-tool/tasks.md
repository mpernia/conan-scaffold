# Tasks: conan-scaffold-tool

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | ~1,500–1,700 |
| 400-line budget risk | High |
| Chained PRs recommended | Yes |
| Suggested split | Single PR (size exception granted) |
| Delivery strategy | exception-ok |
| Chain strategy | size-exception |

Decision needed before apply: No  
Chained PRs recommended: Yes  
Chain strategy: size-exception  
400-line budget risk: High  

## Suggested Work Units

| Unit | Goal | Likely PR | Notes |
|------|------|-----------|-------|
| 1 | Full CLI tool implementation | Single PR | exception-ok means maintainer accepted size exception |

## Phase 1: Foundation — Project Setup & Templates

- [ ] **T-001** Create `pyproject.toml` with deps (click, jinja2, requests, pyyaml), entry point `conan-scaffold = conan_scaffold.cli:cli`, and dev deps
  - Files: `pyproject.toml`, `src/conan_scaffold/__init__.py`
  - Deps: none
  - AC: `pip install -e .` works, `conan-scaffold --help` prints help

- [ ] **T-002** Create 6 Jinja2 templates matching CCI conventions
  - Files: `src/conan_scaffold/templates/conanfile.py.j2`, `conandata.yml.j2`, `config.yml.j2`, `test_package/conanfile.py.j2`, `test_package/CMakeLists.txt.j2`, `test_package/test_package.cpp.j2`
  - Deps: T-001
  - AC: Each template renders with valid YAML/Python/Cmake syntax given PackageInfo

## Phase 2: GitHub API Client

- [ ] **T-003** Create `github.py` with `GithubClient`, cascading auth (token → `gh api` → anonymous), `fetch_repo()`, `fetch_releases()`, `_resolve_url()`, `RepoInfo` and `ReleaseInfo` dataclasses
  - Files: `src/conan_scaffold/github.py`
  - Deps: T-001
  - AC: URL parsing rejects non-github; auth falls back gracefully; GitHubAPIError on network failure

## Phase 3: Metadata Scraper

- [ ] **T-004** Create `scraper.py` with `parse_releases()`, `pick_latest()` (filters pre-release), `normalize_version()` (strips `v` prefix), `extract_metadata()`
  - Files: `src/conan_scaffold/scraper.py`
  - Deps: T-001
  - AC: v1.0.0 → "1.0.0"; pre-releases filtered; empty list → None; license/homepage extracted from repo JSON

## Phase 4: Template Scaffold Engine

- [ ] **T-005** Create `scaffold.py` with `ScaffoldEngine` (6 `render_*` methods, `write()`), `PackageInfo` dataclass, Jinja2 `Environment` setup
  - Files: `src/conan_scaffold/scaffold.py`
  - Deps: T-002 (templates must exist)
  - AC: `render_conanfile()` produces valid Python; `write()` creates file tree under target dir; ScaffoldError on render failure

## Phase 5: Validation Module

- [ ] **T-006** Create `validate.py` with `Validator` (11 checklist checks including file existence, AST parse, YAML parse, SPDX check, version match), `CheckResult` dataclass, `report()` with color-coded table (red/yellow/cyan)
  - Files: `src/conan_scaffold/validate.py`
  - Deps: T-001
  - AC: Missing conanfile.py → `[ERROR]`; SPDX mismatch → `[WARN]`; exit code 2 on errors, 1 on warnings-only, 0 on clean

## Phase 6: Git / PR Workflow

- [ ] **T-007** Create `git_workflow.py` with `GitWorkflow` (ensure_fork, create_branch, commit_all, push, create_pr), `GitWorkflowError`, dry-run mode, CCI branch naming and commit message convention
  - Files: `src/conan_scaffold/git_workflow.py`
  - Deps: T-001
  - AC: `gh auth status` verified before any command; branch named `{name}/version_{version}`; dry-run prints actions without executing; PR URL returned on success

## Phase 7: CLI Wiring

- [ ] **T-008** Create `cli.py` with Click group + 5 commands (`init`, `validate`, `create`, `pr`, `version`) wired to all modules, `--verbose`/`--yes` global options, error handling with Click colors
  - Files: `src/conan_scaffold/cli.py`
  - Deps: T-003, T-004, T-005, T-006, T-007
  - AC: `init` calls github → scraper → scaffold pipeline; `pr` calls git_workflow; `version` prints package version; errors exit with correct codes

## Phase 8: Tests & Fixtures

- [ ] **T-009** Create test fixtures: `github_repo.json`, `github_releases.json`, `valid_recipe/` dir, `invalid_recipe/` dir
  - Files: `tests/fixtures/`
  - Deps: T-006 (valid recipe structure known)
  - AC: Fixtures match real GitHub API shape; valid recipe passes all checks; invalid recipe fails expected checks

- [ ] **T-010** Create `conftest.py` and unit tests for all modules: mock `requests` for github, snapshot for scaffold, subprocess mock for git_workflow, tmp_path for validate
  - Files: `tests/conftest.py`, `tests/test_github.py`, `tests/test_scraper.py`, `tests/test_scaffold.py`, `tests/test_validate.py`
  - Deps: T-003, T-004, T-005, T-006, T-007, T-009
  - AC: `pytest` passes with ≥90% coverage on core modules; each spec scenario has a corresponding test

## Phase 9: Documentation

- [ ] **T-011** Create `README.md` with install guide (pipx+pip), 5 command examples, autocomplete setup, CCI contribution flow, dev setup
  - Files: `README.md`
  - Deps: T-008 (final CLI shape known)
  - AC: README contains installable examples for all 5 commands; autocomplete env var documented
