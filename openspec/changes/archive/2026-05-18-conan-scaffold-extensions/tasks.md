# Tasks: conan-scaffold-extensions

Decision needed before apply: No
Chained PRs recommended: Yes
Chain strategy: size-exception
400-line budget risk: High

~1400-1600 changed lines (code + tests). exception-ok accepted. Single PR with size-exception.

## Phase 1: PR Template Customization (S)
- [ ] 1.1 Add `--pr-template` flag to `pr` — cli.py
- [ ] 1.2 Jinja2 search order + rendering — git_workflow.py
- [ ] 1.3 Fallback on template not found or render error
- [ ] 1.4 Tests: custom, default, search order, fallback

## Phase 2: Multi-Version Support (M)
- [ ] 2.1 `--all/--since/--versions/--include-prerelease` with MutuallyExclusiveOption — cli.py
- [ ] 2.2 `sort_versions_semver()` + `calculate_sha256_many()` — scraper.py
- [ ] 2.3 Multi-entry conandata.yml.j2 + config.yml.j2
- [ ] 2.4 Multi-version PackageInfo — scaffold.py
- [ ] 2.5 Tests: pagination, semver, sha256 parallel, mutual exclusion, tag fallback, exit 3

## Phase 3: Provider ABC + Build Detection (L)
- [x] 3.1 `providers/` subpackage: `__init__.py`, `base.py` (RepoProvider ABC)
- [x] 3.2 Extract GitHubProvider from github.py client logic
- [x] 3.3 Keep RepoInfo/ReleaseInfo + error classes in github.py (backward compat)
- [x] 3.4 Wire ProviderFactory into cli.py
- [x] 3.5 BuildDetector.detect() sentinel priority — detector.py
- [x] 3.6 `--build auto|cmake|meson|autotools|header-only` — cli.py
- [x] 3.7 `build_system` on PackageInfo — scaffold.py
- [x] 3.8 conanfile.py.j2 conditionals for 4 build systems
- [x] 3.9 Tests: detection priority, template output, --build override, exit 6

## Phase 4: GitLab + Bitbucket Providers (L)
- [ ] 4.1 GitLabProvider (REST v4, GITLAB_TOKEN, pagination)
- [ ] 4.2 BitbucketProvider (REST 2.0, BITBUCKET_APP_PASSWORD)
- [ ] 4.3 Provider error hierarchy (ProviderError → AuthError, NotFoundError, RateLimitError)
- [ ] 4.4 Self-hosted GitLab via `--host` in ProviderFactory
- [ ] 4.5 Tests: dispatch, auth cascade, pagination, unsupported provider exit 2

## Files by Phase

**Phase 1**: `cli.py`, `git_workflow.py`
**Phase 2**: `cli.py`, `scraper.py`, `scaffold.py`, `conandata.yml.j2`, `config.yml.j2`
**Phase 3**: `providers/{__init__,base,github_provider,factory}.py`, `detector.py`, `github.py`, `cli.py`, `scaffold.py`, `conanfile.py.j2`
**Phase 4**: `providers/{gitlab_provider,bitbucket_provider}.py`, `cli.py`

## Dependencies

Phases 1+2 independent (parallel). Phase 3 depends on 1+2 (cli.py conflicts). Phase 4 depends on 3 (inherits ABC, uses Factory).
