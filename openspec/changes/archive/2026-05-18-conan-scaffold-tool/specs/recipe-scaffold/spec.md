# recipe-scaffold Specification

## Purpose

Scaffold a complete conan-center-index recipe from a GitHub URL by scraping metadata, detecting versions, and rendering templates.

## Requirements

### Requirement: GitHub URL Parsing

The system MUST parse the owner, repo, and optional ref from a `https://github.com/{owner}/{repo}` URL. It MUST reject non-GitHub URLs and malformed paths with a non-zero exit code.

#### Scenario: Valid GitHub URL

- GIVEN a valid URL `https://github.com/nlohmann/json`
- WHEN the user runs `conan-scaffold init https://github.com/nlohmann/json`
- THEN the system extracts `owner=nlohmann`, `repo=json`

#### Scenario: Non-GitHub URL rejected

- GIVEN a URL `https://gitlab.com/owner/repo`
- WHEN the user runs `conan-scaffold init <url>`
- THEN the system exits with code 2 and prints "Only GitHub URLs are supported"

### Requirement: Repo Metadata Scraping

The system MUST fetch repo description, topics, and SPDX license from `GET /repos/{owner}/{repo}`. It MUST fall back to `gh api` when `GITHUB_TOKEN` is unset or the unauthenticated rate limit is exhausted.

#### Scenario: Authenticated scrape with token

- GIVEN `GITHUB_TOKEN` is set
- WHEN the system requests repo metadata
- THEN it uses `Authorization: Bearer` header and returns description, topics, and license SPDX ID

#### Scenario: GitHub API rate limited

- GIVEN the anonymous API returns 403 rate limit
- WHEN the system attempts metadata fetch
- THEN it falls back to `gh api repos/{owner}/{repo}` with a clear warning

### Requirement: Release Version Detection

The system MUST list releases from `GET /repos/{owner}/{repo}/releases`, filter to GA releases (no pre-release), and select the latest. The user MAY specify `--version` to pin.

#### Scenario: Latest stable version

- GIVEN a repo with releases v1.0.0, v1.1.0, v2.0.0-rc1
- WHEN no `--version` is provided
- THEN the system selects v1.1.0 (latest non-pre-release)

#### Scenario: No releases found

- GIVEN a repo with zero releases
- WHEN the user runs `init`
- THEN the system exits with code 3 and prints "No releases found"

### Requirement: Template Rendering

The system MUST render Jinja2 templates for `conanfile.py`, `conandata.yml`, `config.yml`, `test_package/CMakeLists.txt`, `test_package/conanfile.py`, and `test_package/test_v1.cpp`. Auto-filled fields (name, version, homepage, license, description, topics, sha256) MUST derive from scraped metadata. Recipe-name fields (description, topics, license) MUST be editable by the user via interactive prompts.

#### Scenario: Full scaffold generation

- GIVEN repo metadata and a selected version
- WHEN `conan-scaffold init` completes
- THEN 6 files are created under `{output_dir}/{recipe_name}/` matching CCI naming conventions and YAML/INI/Python syntax is valid

### Requirement: GITHUB_TOKEN Handling

The system MUST read `GITHUB_TOKEN` from the environment. If unset, it MUST attempt unauthenticated API calls and fall back to `gh api` with user-facing notices.

#### Scenario: Token absent, gh available

- GIVEN `GITHUB_TOKEN` is unset but `gh` is installed
- WHEN scraping triggers
- THEN the system uses `gh api` transparently with notice "Using gh CLI for API auth"
