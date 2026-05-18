# Design: conan-scaffold-extensions

## Technical Approach

Four additive features behind independent flags, delivered in dependency order: PR templates (smallest) → Multi-version → Build detection → Provider pattern (largest). Zero regression — existing code paths unchanged, every feature behind its own CLI flag.

## Architecture Decisions

### 1. Provider Pattern: ABC

| Option | Tradeoff | Decision |
|--------|----------|----------|
| `abc.ABC` | Enforced contract at instantiation, natural for `requests.Session` wrapping | **Chosen** — all providers share auth/session setup |
| `Protocol` | Structural typing, no inheritance | Rejected — every provider needs the same session boilerplate |
| Simple dispatch | No abstraction, duplicated auth | Rejected — 3 providers would fork too much |

Extract `GithubClient` → `GitHubProvider(RepoProvider)`. Keep `RepoInfo`/`ReleaseInfo` in `github.py` as provider-agnostic shared types, re-exported from `providers/__init__.py`.

### 2. Template Strategy: single conanfile.py.j2 with conditionals

| Option | Tradeoff | Decision |
|--------|----------|----------|
| Single template + `{% if %}` | One file, easy to maintain | **Chosen** — 4 build systems (cmake, meson, autotools, header-only) don't warrant 4 files |
| Per-build-system templates | Cleaner per-system logic | Rejected — massive duplication, test_package templates also need variants |

Add `build_system` field to `PackageInfo`. The template uses `{% if build_system == "meson" %}...{% elif build_system == "autotools" %}...{% endif %}`.

### 3. Version Flags: Click mutually exclusive group

| Option | Tradeoff | Decision |
|--------|----------|----------|
| `click.MutuallyExclusiveOption` (custom class) | Enforced at CLI layer, fails fast | **Chosen** — single line per option, standard Click feel |
| Post-hoc validation in `init()` | Works but error messages vary | Rejected — user gets error only after URL fetch |
| `--versions` as `multiple=True` | Simpler | Rejected — can't express `--all` vs `--versions` semantics |

Custom `MutuallyExclusiveOption` click option class for `--version`/`--all`/`--since`/`--versions`. Output: single recipe dir with multi-entry `conandata.yml` + `config.yml`.

### 4. SHA256 Parallelization: ThreadPoolExecutor

| Option | Tradeoff | Decision |
|--------|----------|----------|
| `concurrent.futures.ThreadPoolExecutor` | Simple, works with `requests` (blocking I/O) | **Chosen** — matches existing sync code, no new deps |
| `asyncio` + `aiohttp` | Higher concurrency | Rejected — full call chain refactor, no existing async infra |

`ThreadPoolExecutor(max_workers=4)`. New `calculate_sha256_many(urls: list[str]) → dict[str, str]` in `scraper.py`.

### 5. Provider Package Layout: `providers/` subpackage

| Option | Tradeoff | Decision |
|--------|----------|----------|
| `providers/` subpackage | Clean namespace, scalable | **Chosen** — matches proposal, easy to add providers |
| Flat modules in root | Simpler imports | Rejected — root directory grows with each provider |

## Data Flow

```
URL ──→ ProviderFactory.from_url()
         ├── GitHubProvider   ──→ api.github.com
         ├── GitLabProvider   ──→ gitlab.com/api/v4
         └── BitbucketProvider ──→ api.bitbucket.org/2.0
              │
              ▼
         RepoInfo ──→ ReleaseInfo[]
              │            │
              ▼            ▼
         BuildDetector  ThreadPoolExecutor
         (sentinel      (calculate_sha256_many)
          HEAD batch)
              │            │
              └─────┬──────┘
                    ▼
         PackageInfo(build_system=..., versions=[...])
                    │
                    ▼
         ScaffoldEngine.render_all()
              │  conanfile.py (conditional on build_system)
              │  conandata.yml (multi-entry if many versions)
              │  config.yml (multi-entry)
              ▼
         GitWorkflow ──→ PR with Jinja2-rendered body
```

## File Changes

| File | Action | Description |
|------|--------|-------------|
| `src/conan_scaffold/providers/__init__.py` | Create | Export `RepoProvider`, `ProviderFactory` |
| `src/conan_scaffold/providers/base.py` | Create | `RepoProvider` ABC: `fetch_repo`, `fetch_releases`, `fetch_file`, `resolve_url` |
| `src/conan_scaffold/providers/github_provider.py` | Create | `GitHubProvider(RepoProvider)` — extracted from `github.py` |
| `src/conan_scaffold/providers/gitlab_provider.py` | Create | `GitLabProvider(RepoProvider)` — REST via `gitlab.com/api/v4` |
| `src/conan_scaffold/providers/bitbucket_provider.py` | Create | `BitbucketProvider(RepoProvider)` — REST via `api.bitbucket.org/2.0` |
| `src/conan_scaffold/providers/factory.py` | Create | `ProviderFactory.from_url(url) → RepoProvider` with regex dispatch |
| `src/conan_scaffold/detector.py` | Create | `BuildDetector.detect(provider, url) → str` — sentinel HEAD batch |
| `src/conan_scaffold/github.py` | Refactor | Keep only `RepoInfo`/`ReleaseInfo` dataclasses + error classes. Move client logic to `providers/github_provider.py` |
| `src/conan_scaffold/scraper.py` | Modify | Add `calculate_sha256_many()`, `sort_versions_semver()` |
| `src/conan_scaffold/scaffold.py` | Modify | `PackageInfo.build_system: str`, pass `build_system` in render context |
| `src/conan_scaffold/cli.py` | Modify | New flags; use `ProviderFactory` not direct `GithubClient` |
| `src/conan_scaffold/git_workflow.py` | Modify | `build_pr_body()` accepts `--pr-template` path; search `~/.config/conan-scaffold/pr-template.md.j2` |
| `src/conan_scaffold/templates/conanfile.py.j2` | Modify | Add `{% if build_system == "meson" %}...{% elif build_system == "autotools" %}...{% elif build_system == "header-only" %}...{% else %}...{% endif %}` |

## Interfaces / Contracts

```python
# providers/base.py
class RepoProvider(ABC):
    def __init__(self, *, cache: bool = True) -> None: ...
    @abstractmethod
    def fetch_repo(self, url: str) -> RepoInfo: ...
    @abstractmethod
    def fetch_releases(self, url: str) -> list[dict]: ...
    @abstractmethod
    def fetch_file(self, url: str, path: str) -> str | None: ...

# providers/factory.py
class ProviderFactory:
    @staticmethod
    def from_url(url: str) -> RepoProvider: ...

# providers/github_provider.py
GITHUB_URL_RE = re.compile(
    r"^https?://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?(?:/.*)?$"
)

# providers/gitlab_provider.py
GITLAB_URL_RE = re.compile(
    r"^https?://gitlab\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?(?:/.*)?$"
)
GITLAB_API_BASE = "https://gitlab.com/api/v4"

# providers/bitbucket_provider.py
BITBUCKET_URL_RE = re.compile(
    r"^https?://bitbucket\.org/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?(?:/.*)?$"
)
BITBUCKET_API_BASE = "https://api.bitbucket.org/2.0"

# detector.py
SENTINEL_PRIORITY: list[tuple[str, str]] = [
    ("CMakeLists.txt",   "cmake"),
    ("meson.build",      "meson"),
    ("configure.ac",     "autotools"),
    ("Makefile.am",      "autotools"),
]
class BuildDetector:
    @staticmethod
    def detect(provider: RepoProvider, url: str) -> str: ...
```

Auth cascade per provider:
- **GitHub**: `GITHUB_TOKEN` env → `gh api` fallback → anonymous
- **GitLab**: `GITLAB_TOKEN` env → anonymous (rate-limited: 60/hr vs 600/min authed)
- **Bitbucket**: `BITBUCKET_APP_PASSWORD` env → anonymous (1000/hr unauthed)

## Error Handling Strategy

| Error | Where | Behavior |
|-------|-------|----------|
| Unsupported URL | `ProviderFactory.from_url()` | `ValueError("Unsupported provider. Supported: github.com, gitlab.com, bitbucket.org")` |
| Provider API error | Each provider's `_do_request` | Provider-specific subclass of `ProviderError(RepoProviderError)` |
| Build detection failure | `BuildDetector.detect()` | Return `"cmake"` (safest default) with `logger.warning` |
| Multi-version SHA256 partial failure | `calculate_sha256_many()` | Log failures per URL, return partial dict with missing entries |
| PR template not found | `GitWorkflow.build_pr_body()` | Fall back to default hardcoded template |
| PR template Jinja2 error | Same | Fall back to default template, log warning |

## Testing Strategy

| Layer | What | How |
|-------|------|-----|
| Unit | Auth cascade per provider | Monkeypatch env vars + mock `subprocess.run` + mock session |
| Unit | `ProviderFactory.from_url()` | URL regex tests: github.com, gitlab.com, bitbucket.org, invalid |
| Unit | `GitLabProvider.fetch_releases()` | `responses` library for paginated GitLab API |
| Unit | `BitbucketProvider.fetch_releases()` | `responses` for Bitbucket 2.0 API |
| Unit | `BuildDetector.detect()` | Mock `fetch_file` returning sentinel marker content per priority |
| Unit | `calculate_sha256_many()` | Mock `requests.get` for each URL, verify ThreadPoolExecutor dispatch |
| Unit | `sort_versions_semver()` | Pure: `["1.0.0", "2.0.0-rc1", "1.0.1"]` → `["1.0.0", "1.0.1", "2.0.0-rc1"]` |
| Unit | `MutuallyExclusiveOption` group | Click runner: `--version 1.0 --all` → exit 2 |
| Unit | `GitWorkflow.build_pr_body()` with template | Provide Jinja2 fixture, verify rendering with release context |
| Unit | Template conditionals | `ScaffoldEngine` with `PackageInfo(build_system="meson")` → check Meson imports in output |
| Unit | Multi-version conandata.yml | `PackageInfo` with `versions=[{version, sha256, url}]` → multi-entry YAML |
| Integration | `init` with `--all` | Click runner + mocked provider chain returning 3 releases |
| Legacy | Existing tests | All existing 78 tests must pass unmodified |

## Open Questions

- None blocking. Confirmed: `RepoInfo`/`ReleaseInfo` stay in `github.py` to minimize diff, re-exported via `providers/__init__.py`. Error classes (`NotFoundError`, `RateLimitError`, `GitHubAPIError`) stay alongside their dataclasses for backward compat.
