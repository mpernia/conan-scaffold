# recipe-scaffold Specification

## Purpose

Scaffold a complete conan-center-index recipe from a GitHub URL by scraping metadata, detecting versions, and rendering templates.

## Requirements

### Requirement: Provider URL Parsing

The system MUST parse the owner, repo, and provider from `https://{provider}/{owner}/{repo}` URLs. It MUST support GitHub (`github.com`), GitLab (`gitlab.com`), and Bitbucket (`bitbucket.org`) via the `RepoProvider` factory. It MUST reject unsupported providers and malformed paths with a non-zero exit code.
(Previously: Only GitHub URLs were supported. Now any provider via RepoProvider factory.)

#### Scenario: Valid GitHub URL

- GIVEN a valid URL `https://github.com/nlohmann/json`
- WHEN the user runs `conan-scaffold init https://github.com/nlohmann/json`
- THEN the system extracts `provider=github`, `owner=nlohmann`, `repo=json`

#### Scenario: Valid GitLab URL

- GIVEN a URL `https://gitlab.com/libfoo/libfoo`
- WHEN the user runs `conan-scaffold init <url>`
- THEN the system extracts `provider=gitlab`, `owner=libfoo`, `repo=libfoo`

#### Scenario: Unsupported provider rejected

- GIVEN a URL `https://gitea.com/owner/repo`
- WHEN the user runs `conan-scaffold init <url>`
- THEN the system exits with code 2 and prints "Unsupported repository provider"

### Requirement: Repo Metadata Scraping (Provider-Agnostic)

The system MUST fetch repo description, topics, and SPDX license from the resolved provider's API. It MUST fall back to token-based or anonymous requests per provider auth strategy.

#### Scenario: Authenticated scrape with token

- GIVEN `GITHUB_TOKEN` is set for a GitHub repo
- WHEN the system requests repo metadata
- THEN it uses `Authorization: Bearer` header and returns description, topics, and license SPDX ID

#### Scenario: GitLab metadata fetch

- GIVEN a GitLab URL and `GITLAB_TOKEN` is set
- WHEN the system requests repo metadata
- THEN it sends `PRIVATE-TOKEN` header and fetches project description, tag list, and license

### Requirement: Release Version Detection (Multi-Version Aware)

The system MUST list releases from the provider's API. The user MAY specify `--version` to pin a single version, `--all` for all versions, `--since <ver>` for versions >= boundary, or `--versions <csv>` for specific versions. `--version` is mutually exclusive with `--all`, `--since`, and `--versions`. If no version flag is given, the system MUST select the latest stable release.
(Previously: Only `--version` and latest-stable selection existed. Now supports --all, --since, --versions, with mutual exclusion.)

#### Scenario: Latest stable version (default behavior unchanged)

- GIVEN a repo with releases v1.0.0, v1.1.0, v2.0.0-rc1
- WHEN no version flag is provided
- THEN the system selects v1.1.0 (latest non-pre-release) — same behavior as before

#### Scenario: --all with pagination

- GIVEN a repo with 35 releases
- WHEN `--all` is provided
- THEN the system fetches all 35 releases across multiple API pages

#### Scenario: No releases found

- GIVEN a repo with zero releases and zero tags
- WHEN the user runs `init`
- THEN the system exits with code 3 and prints "No versions found for this repository"

### Requirement: Template Rendering

The system MUST render Jinja2 templates for `conanfile.py`, `conandata.yml`, `config.yml`, `test_package/CMakeLists.txt`, `test_package/conanfile.py`, and `test_package/test_v1.cpp`. Auto-filled fields (name, version, homepage, license, description, topics, sha256) MUST derive from scraped metadata. Recipe-name fields (description, topics, license) MUST be editable by the user via interactive prompts.

#### Scenario: Full scaffold generation

- GIVEN repo metadata and a selected version
- WHEN `conan-scaffold init` completes
- THEN 6 files are created under `{output_dir}/{recipe_name}/` matching CCI naming conventions and YAML/INI/Python syntax is valid

