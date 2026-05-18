# Design: conan-scaffold-tool

## Technical Approach

Single Python 3.10+ CLI package. Click drives 5 commands (`init`, `validate`, `create`, `pr`, `version`). Each command maps to one module: `github.py` fetches metadata, `scraper.py` normalizes releases, `scaffold.py` renders Jinja2 templates, `validate.py` checks structure, `git_workflow.py` wraps `gh` CLI. Templates ship as package data under `src/conan_scaffold/templates/`.

```
URL ──→ github.py ──→ scraper.py ──→ scaffold.py ──→ filesystem
         ↗ ↘              │
    gh fallback  cache    release/version metadata
```

## Architecture Decisions

| Decision | Options | Chosen | Rationale |
|----------|---------|--------|-----------|
| HTTP client | `requests` vs `httpx` vs `urllib` | `requests` | Proposal specifies it; most installed in Python ecosystems. Single synchronous calls only. |
| Auth strategy | token env var → `gh api` → anonymous | Cascading fallback | CCI is public data. Token in `GITHUB_TOKEN` env var is standard. `gh api` works when user is authenticated with `gh`. Anonymous as last resort. |
| Template engine | Jinja2 vs stdlib `string.Template` | Jinja2 | CCI conanfile.py needs conditionals (`if shared`), loops (`for source in sources`), filters. Jinja2 is the Python standard for this. |
| Validation engine | Checklist pattern vs pydantic vs json schema | Checklist | Each check is simple (file exists, field present, SPDX valid). Separating checks from data models avoids coupling. |
| PR workflow | PyGithub vs `gh` CLI subprocess | `gh` CLI | PyGithub needs a second token. `gh` is already required for CCI PRs. Subprocess avoids auth duplication. |
| Packaging | pipx via pyproject.toml with entry_points | pyproject.toml | Standard modern Python packaging. Entry point `conan-scaffold` for pipx install. |

## Data Flow

### `init <url>` Sequence

```
User → cli.init(url)
  → github.GithubClient.fetch_repo(url)       # GET /repos/{owner}/{repo}
  → github.GithubClient.fetch_releases(url)   # GET /repos/{owner}/{repo}/releases
  → scraper.parse_releases(json)              # filter GA, normalize versions, pick latest
  → scraper.extract_metadata(json)            # homepage, license, description, topics
  → scaffold.ScaffoldEngine.render(pkg_info)  # Jinja2 → strings
  → scaffold.ScaffoldEngine.write(dir, files) # filesystem
```

### `validate <dir>` Sequence

```
User → cli.validate(dir)
  → validate.Validator.run(dir)
    → check_conanfile_exists(dir)           # error if missing
    → check_conandata_exists(dir)           # error if missing
    → check_config_yml_exists(dir)          # error if missing
    → check_test_package_structure(dir)     # error if incomplete
    → check_conanfile_parseable(dir)        # error if syntax error
    → check_license_spdx(dir)               # warning if non-standard
    → check_yaml_well_formed(dir)           # warning if parse issues
    → check_test_package_structure(dir)     # info with suggestions
  → report(results)                         # table: name | severity | message
```

### `pr <dir>` Sequence

```
User → cli.pr(dir, dry_run=True)
  → git_workflow.detect_fork()              # gh repo fork --remote --dry-run
  → git_workflow.create_branch("cci/scaffold")
  → git_workflow.commit_files(dir)          # git add + git commit
  → git_workflow.push_branch()              # git push fork HEAD
  → git_workflow.create_pr()                # gh pr create --fill
```

## Module Contracts

### `github.py` — GitHub API client

```python
class GithubClient:
    def __init__(self, *, cache: bool = True) -> None

    def fetch_repo(self, url: str) -> RepoInfo
    def fetch_releases(self, url: str) -> list[ReleaseInfo]
    def fetch_file(self, url: str, path: str) -> str | None

    # Internal
    def _resolve_url(self, url: str) -> tuple[str, str]  # → (owner, repo)
    def _request(self, endpoint: str) -> dict | list
    def _auth_headers(self) -> dict[str, str]           # cascading auth

@dataclass
class RepoInfo:
    owner: str; repo: str; homepage: str | None
    license_spdx: str | None; description: str; topics: list[str]
    default_branch: str; stars: int

@dataclass
class ReleaseInfo:
    tag: str; version: str; published: str
    prerelease: bool; tarball_sha256: str | None
```

### `scraper.py` — Metadata extraction

```python
def parse_releases(releases: list[dict]) -> list[ReleaseInfo]
def pick_latest(releases: list[ReleaseInfo]) -> ReleaseInfo | None
def extract_metadata(repo_json: dict) -> RepoInfo
def normalize_version(tag: str) -> str  # strip 'v' prefix, clean
```

### `scaffold.py` — Template rendering + file generation

```python
class ScaffoldEngine:
    def __init__(self, templates_dir: Path | None = None)

    def render_conanfile(self, info: PackageInfo) -> str
    def render_conandata(self, info: PackageInfo) -> str
    def render_config(self, info: PackageInfo) -> str
    def render_test_conanfile(self, info: PackageInfo) -> str
    def render_test_cmake(self, info: PackageInfo) -> str
    def render_test_source(self, info: PackageInfo) -> str

    def write(self, target_dir: str, files: dict[str, str]) -> list[Path]

@dataclass
class PackageInfo:
    name: str; version: str; homepage: str; license: str
    description: str; topics: list[str]; sha256: str
    url: str  # source tarball
```

### `validate.py` — Checklist validation

```python
@dataclass
class CheckResult:
    name: str; severity: str  # "error" | "warning" | "info"
    message: str; path: str | None

class Validator:
    checks: list[Callable[[Path], CheckResult | None]]
    def run(self, recipe_dir: str) -> list[CheckResult]
    def report(self, results: list[CheckResult]) -> str
```

### `git_workflow.py` — `gh` CLI wrapper

```python
class GitWorkflow:
    def __init__(self, *, dry_run: bool = False) -> None

    def ensure_fork(self) -> bool
    def create_branch(self, name: str) -> None
    def commit_all(self, recipe_dir: str, message: str) -> None
    def push(self) -> None
    def create_pr(self, title: str, body: str) -> str  # returns PR URL

class GitWorkflowError(Exception):
    def __init__(self, message: str, command: str, exit_code: int) -> None
```

## Template Strategy

**Setup**: `jinja2.Environment` with `FileSystemLoader(templates_dir)`, `autoescape=False`, `trim_blocks=True`, `lstrip_blocks=True`.

**Templates** (all standalone — no inheritance needed for 6 files):

| Template | Variables | Notes |
|----------|-----------|-------|
| `conanfile.py.j2` | `name`, `version`, `homepage`, `license`, `description`, `topics` | Class definition with `export_sources`, `source`, `package_id`, `package_info` stubs |
| `conandata.yml.j2` | `url`, `sha256` | Single-source entry for latest release |
| `config.yml.j2` | `name`, `version`, `homepage` | CCI `config.yml` metadata |
| `test_package/conanfile.py.j2` | `name` | Minimal `test_package` with `requires` |
| `test_package/CMakeLists.txt.j2` | — | Static CMake project template |
| `test_package/test_package.cpp.j2` | `name` | Include header, basic smoke test |

## CLI Click Design

```python
@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompts")
@click.pass_context
def cli(ctx: click.Context, verbose: bool, yes: bool) -> None

@cli.command()
@click.argument("url")
@click.option("--dir", "-d", default=".", help="Output directory")
def init(url: str, dir: str) -> None

@cli.command()
@click.argument("dir", type=click.Path(exists=True, file_okay=False))
def validate(dir: str) -> None

@cli.command()
@click.argument("dir", type=click.Path(exists=True, file_okay=False))
def create(dir: str) -> None

@cli.command()
@click.argument("dir", type=click.Path(exists=True, file_okay=False))
@click.option("--dry-run", is_flag=True, help="Show changes without pushing")
@click.option("--message", "-m", default=None, help="Commit message")
def pr(dir: str, dry_run: bool, message: str | None) -> None

@cli.command("version")
def version() -> None  # prints importlib.metadata.version("conan-scaffold")
```

**Autocomplete**: Click supports shell autocomplete natively via `_CONAN_SCAFFOLD_COMPLETE` env var — documented in README.

## Validation Rules Engine

| Rule | Severity | Check |
|------|----------|-------|
| `conanfile_exists` | error | `conanfile.py` present |
| `conandata_exists` | error | `conandata.yml` present |
| `config_yml_exists` | error | `config.yml` present |
| `test_package_exists` | error | `test_package/` directory |
| `test_conanfile_exists` | error | `test_package/conanfile.py` |
| `conanfile_parseable` | error | Valid Python syntax via `ast.parse` |
| `conandata_parseable` | warning | Valid YAML |
| `spdx_license` | warning | License field matches SPDX list |
| `version_format` | warning | Version follows semver-ish pattern |
| `test_source_exists` | info | `test_package/test_package.cpp` present |
| `cmake_exists` | info | `test_package/CMakeLists.txt` present |

**Reporting format**: Table with columns: `Name`, `Severity`, `Message`, `File`. Colors via Click: red=error, yellow=warning, cyan=info. Exits with code 2 on errors, code 1 on warnings-only, code 0 on clean.

## Error Handling Strategy

| Scenario | Exception | User Message |
|----------|-----------|--------------|
| Network failure | `GithubAPIError` | `✗ Could not fetch {url}: {reason}` |
| No releases found | `GithubAPIError` | `✗ No GA releases found for {repo}` |
| Invalid GitHub URL | `click.BadParameter` | `✗ Invalid GitHub URL: must be github.com/{owner}/{repo}` |
| `gh` not installed | `GitWorkflowError` | `✗ gh CLI not found. Install from https://cli.github.com` |
| Validation errors | Exit code 2 | Table of errors → `✗ Validation failed` |
| Template render error | `ScaffoldError` | `✗ Failed to render {template}: {detail}` |

**Debug logging**: `--verbose` enables `logging.DEBUG` with module-level loggers. All HTTP requests, cached responses, and subprocess commands are logged.

## Testing Strategy

| Layer | What | Approach |
|-------|------|----------|
| Unit: github | `fetch_repo`, `fetch_releases`, auth cascade | Mock `requests.get` with fixture JSON. Test token → gh → anonymous chain. |
| Unit: scraper | `parse_releases`, `pick_latest`, `normalize_version` | Pure functions, no network. Fixture JSON in `tests/fixtures/` |
| Unit: scaffold | `render_*` methods output | Snapshot tests — render to `tmp_path`, assert file tree and content patterns |
| Unit: validate | Each check function | Create broken structure in `tmp_path`, assert result severity |
| Unit: git_workflow | `ensure_fork`, `commit_all` | Mock `subprocess.run`, assert command strings |
| Integration: init | Full `init <url>` pipeline | Local HTTP fixture server or recorded responses |
| E2E: create | `conan create` on generated recipe | Requires Conan installed — CI integration test |

**Fixture data**: `tests/fixtures/` contains:
- `github_repo.json` — real-ish repo response (fmt, zlib, etc.)
- `github_releases.json` — 5-10 releases, mixed GA/pre-release
- `valid_recipe/` — known-good CCI recipe structure
- `invalid_recipe/` — broken structure for validation tests

**Mock strategy**: `responses` library (or `pytest-httpserver`) for GitHub API. `pytest-subprocess` for `gh` and `conan` subprocess calls. No live network in unit tests.

## Packaging

**`pyproject.toml`**:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.backends._legacy:_Backend"

[project]
name = "conan-scaffold"
version = "0.1.0"
description = "Generate conan-center-index recipe scaffolds from GitHub URLs"
requires-python = ">=3.10"
dependencies = [
    "click>=8.0",
    "jinja2>=3.0",
    "requests>=2.28",
    "pyyaml>=6.0",
]

[project.scripts]
conan-scaffold = "conan_scaffold.cli:cli"

[project.optional-dependencies]
dev = [
    "pytest>=7.0",
    "pytest-snapshot",
    "responses",
    "pytest-subprocess",
    "pytest-httpserver",
    "build",
]
```

**Entry point**: `conan-scaffold` → `cli:cli`. Installed via `pipx install .` or `pip install .`.

**Minimum Python**: 3.10 — uses `str | None` syntax, `@dataclass`, `importlib.metadata`.

## File Manifest

| File | Action |
|------|--------|
| `pyproject.toml` | Create |
| `src/conan_scaffold/__init__.py` | Create |
| `src/conan_scaffold/cli.py` | Create |
| `src/conan_scaffold/github.py` | Create |
| `src/conan_scaffold/scraper.py` | Create |
| `src/conan_scaffold/scaffold.py` | Create |
| `src/conan_scaffold/validate.py` | Create |
| `src/conan_scaffold/git_workflow.py` | Create |
| `src/conan_scaffold/templates/conanfile.py.j2` | Create |
| `src/conan_scaffold/templates/conandata.yml.j2` | Create |
| `src/conan_scaffold/templates/config.yml.j2` | Create |
| `src/conan_scaffold/templates/test_package/conanfile.py.j2` | Create |
| `src/conan_scaffold/templates/test_package/CMakeLists.txt.j2` | Create |
| `src/conan_scaffold/templates/test_package/test_package.cpp.j2` | Create |
| `tests/conftest.py` | Create |
| `tests/test_github.py` | Create |
| `tests/test_scraper.py` | Create |
| `tests/test_scaffold.py` | Create |
| `tests/test_validate.py` | Create |
| `tests/fixtures/github_repo.json` | Create |
| `tests/fixtures/github_releases.json` | Create |
| `tests/fixtures/valid_recipe/` | Create |
| `tests/fixtures/invalid_recipe/` | Create |
| `README.md` | Create |

## Open Questions

- [ ] Use `responses` or `pytest-httpserver` for HTTP mocking? Both work; `responses` is lighter but `pytest-httpserver` supports richer assertions.
- [ ] Should SHA256 fall back to `gh api` for release assets when GitHub REST API doesn't include it? REST API v3 doesn't include SHA256 in release assets — needs either `gh api` (which returns it) or manual download+hash.
- [ ] Conan 2 only, or detect Conan 1 vs 2? CCI uses Conan 2, but some users may have Conan 1. Conan 2 has different `conan create` output format.

**Status**: success
**Summary**: Design created for `conan-scaffold-tool`. Documented 6 module contracts, 5 data flows, validation rules engine with 11 checks, CLI structure with 5 commands, and full testing strategy.
**Artifacts**: `openspec/changes/conan-scaffold-tool/design.md` + Engram `sdd/conan-scaffold/design`
**Next**: sdd-tasks
**Risks**: SHA256 acquisition via REST API may need `gh api` fallback (noted in open questions); Conan version detection may add complexity.
**Skill Resolution**: none — no registry found
