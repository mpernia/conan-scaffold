# Proposal: conan-scaffold-tool

## Intent

CLI that generates complete conan-center-index recipe scaffolds from a GitHub URL, validates them, and optionally opens a PR.

## Scope

### In Scope
- 5-command CLI: `init`, `validate`, `create`, `pr`, `version`
- GitHub metadata scraping (repo info, releases, tags)
- SHA256 tarball verification
- Jinja2 templates: conanfile.py, conandata.yml, config.yml, test_package/
- Recipe validation (structure + metadata)
- CCI PR workflow: fork → branch → commit → push via `gh`
- Single Python package (Click + Jinja2)

### Out of Scope (v1)
- Non-CMake build templates | Custom options beyond shared/fPIC | Patches
- Auto package_info | Full CCI review compliance | Web UI/API

## Capabilities

### New Capabilities
- `recipe-scaffold`: Scaffold CCI recipe from GitHub URL
- `recipe-validate`: Validate recipe structure and metadata
- `recipe-create`: Build and test recipe locally via `conan create`
- `cci-pr`: Fork, commit, and open PR to conan-center-index

### Modified Capabilities
None — new project, no existing specs.

## Approach

Single Python package at `src/conan_scaffold/`. Click drives CLI, Jinja2 renders templates, stdlib `urllib` for HTTP. Modules: `cli.py`, `github.py`, `scraper.py`, `scaffold.py`, `validate.py`, `git_workflow.py`. Templates live in `templates/`. Tests use `pytest` with snapshot fixtures.

Validation rejects repos without releases, missing SPDX, and common structural issues. PR workflow uses `gh` CLI with `--dry-run` safety.

## Affected Areas

| Area | Impact | Description |
|------|--------|-------------|
| `src/conan_scaffold/` | New | Full package (6 modules + templates) |
| `tests/` | New | Test suite with fixtures |
| `pyproject.toml` | New | Package metadata and dependencies |
| `openspec/specs/recipe-scaffold/` | New | Capability spec |
| `openspec/specs/recipe-validate/` | New | Capability spec |
| `openspec/specs/recipe-create/` | New | Capability spec |
| `openspec/specs/cci-pr/` | New | Capability spec |

## Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| SHA256 instability (v-prefix) | High | Normalize version format, warn user |
| GitHub API rate limiting | Medium | Use gh CLI (authenticated), cache responses |
| CCI recipe name collision | Medium | Search CCI index first, warn on collisions |
| Pre-release version pick | Medium | Filter non-GA releases, prefer latest stable |
| gh CLI not installed | Low | Detect early, clear error message |

## Rollback Plan

New project — no existing code to break. Revert to last working commit if issues arise. PR workflow gated behind `--dry-run`.

## Dependencies

- Python 3.10+ | Click | Jinja2 | pytest | `gh` CLI (PR workflow)

## Success Criteria

- [ ] `conan-scaffold init <url>` produces a valid, complete recipe scaffold
- [ ] `conan-scaffold validate <dir>` detects malformed recipes
- [ ] `conan-scaffold pr --dry-run` shows correct diff without pushing
- [ ] pytest suite passes with ≥80% coverage
- [ ] Generated conanfile.py is syntactically valid Python
