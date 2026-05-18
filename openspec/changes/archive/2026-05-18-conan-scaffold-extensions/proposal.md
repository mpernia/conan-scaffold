# Proposal: conan-scaffold-extensions

## Intent

Extend conan-scaffold beyond GitHub-only, single-version, CMake-only scaffolds — support multiple providers, multiple versions, build system detection, and customizable PR templates.

## Scope

### In Scope
- **Build system detection**: sentinel-based (CMakeLists.txt → CMake, meson.build → Meson, etc.), `--build auto|cmake|meson|...|header-only` flag
- **Multiple versions**: `--all`, `--since=X.Y.Z`, `--versions=X.Y,Z.A` on `init`; single recipe dir with multi-entry conandata.yml, parallel SHA256
- **GitLab + Bitbucket**: `RepoProvider` ABC, factory dispatch via URL, token-based auth
- **Custom PR templates**: `--pr-template <file>`, Jinja2 rendering with recipe context

### Out of Scope
- Azure DevOps, Gitea, self-hosted providers
- Interactive version picker (flags only)
- Post-hoc build system switching
- GitLab/Bitbucket CI integration

## Capabilities

### New Capabilities
- `build-system-detect`: Auto-detect build system from repo sentinel files; Jinja2 conditionals in conanfile.py template
- `multi-version`: Single recipe dir with multiple versions, parallel SHA256, semver sorting
- `gitlab-bitbucket-provider`: RepoProvider ABC with GitHub/GitLab/Bitbucket impls; URL factory dispatch
- `pr-template-custom`: Custom PR template with `--pr-template`; Jinja2 rendering with recipe context

### Modified Capabilities
- `recipe-scaffold`: URL parsing extends beyond github.com; version detection supports multi-version flags
- `cci-pr`: PR body generation supports custom templates

## Approach

Implement in order: PR templates (smallest) → Multi-version → Build detection → GitLab/Bitbucket (largest). Each feature is additive behind its own flag — zero regression on existing workflows.

## Affected Areas

| Area | Impact | Notes |
|------|--------|-------|
| `cli.py` | Modified | New flags: `--build`, `--all/--since/--versions`, `--pr-template` |
| `github.py` | Refactored | Extract `RepoProvider` ABC |
| `scaffold.py` | Modified | Build system param, multi-version rendering |
| `scraper.py` | Modified | Parallel SHA256; multi-version fetch |
| `git_workflow.py` | Modified | Custom PR template rendering |
| `providers/` | New | `github.py`, `gitlab.py`, `bitbucket.py`, `factory.py` |
| `templates/` | Modified | Jinja2 conditionals for build systems |

## Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| GitLab/Bitbucket API nuances | Med | Provider ABC + integration tests per provider |
| SHA256 + rate limits | Low | ThreadPoolExecutor with configurable workers |
| Build detection false positives | Low | Priority-ordered detection; `--build` override |
| PR template Jinja2 errors | Low | Validate on load; clear error message |

## Rollback Plan

Each feature behind its own flag — existing behavior untouched. Rollback = revert individual feature branch. No migrations, no schema changes.

## Dependencies

None. All features use stdlib + existing deps (requests, click, jinja2, pyyaml).

## Success Criteria

- [ ] `conan-scaffold init https://gitlab.com/owner/repo` succeeds end-to-end
- [ ] `conan-scaffold init --all` generates multi-version conandata.yml + config.yml
- [ ] `conan-scaffold init --build auto` detects CMakeLists.txt → correct conanfile.py
- [ ] `conan-scaffold pr --pr-template custom.md` renders custom PR body
- [ ] All existing tests pass unmodified
