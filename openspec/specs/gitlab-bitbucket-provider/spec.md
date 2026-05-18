# gitlab-bitbucket-provider Specification

## Purpose

Abstract repository provider access behind a common interface supporting GitHub, GitLab, and Bitbucket, enabling `conan-scaffold init` to work with any supported provider URL.

## Requirements

### Requirement: RepoProvider ABC

The system MUST define a `RepoProvider` abstract base class with methods: `fetch_repo() → RepoInfo`, `fetch_releases() → list[ReleaseInfo]`, `fetch_tags() → list[ReleaseInfo]`, `fetch_file(path) → str | None`, and `get_tarball_url(version) → str`.

#### Scenario: Provider interface contract

- GIVEN a `RepoProvider` implementation
- WHEN each method is called
- THEN it returns the expected type and raises `ProviderError` on failure

### Requirement: ProviderFactory Dispatch

The system MUST implement `ProviderFactory.from_url(url, host=None)` that parses the URL and returns the correct provider instance: `github.com` → `GitHubProvider`, `gitlab.com` or `--host` → `GitLabProvider`, `bitbucket.org` → `BitbucketProvider`.

#### Scenario: GitHub URL dispatch

- GIVEN URL `https://github.com/nlohmann/json`
- WHEN `ProviderFactory.from_url(url)` is called
- THEN it returns a `GitHubProvider` instance

#### Scenario: GitLab URL dispatch

- GIVEN URL `https://gitlab.com/libfoo/libfoo`
- WHEN `ProviderFactory.from_url(url)` is called
- THEN it returns a `GitLabProvider` instance

#### Scenario: Bitbucket URL dispatch

- GIVEN URL `https://bitbucket.org/owner/repo`
- WHEN `ProviderFactory.from_url(url)` is called
- THEN it returns a `BitbucketProvider` instance

#### Scenario: Self-hosted GitLab

- GIVEN URL `https://gitlab.internal.company.com/owner/repo` and `--host gitlab.internal.company.com`
- WHEN `ProviderFactory.from_url(url, host=host_str)` is called
- THEN it returns a `GitLabProvider` configured for the custom host

### Requirement: URL Parsing Patterns

The system MUST parse provider URLs with patterns: GitHub `https://github.com/{owner}/{repo}`; GitLab `https://gitlab.com/{owner}/{repo}` (or custom domain); Bitbucket `https://bitbucket.org/{owner}/{repo}`. Git URLs with `.git` suffix MUST be accepted.

#### Scenario: URL with .git suffix

- GIVEN URL `https://github.com/nlohmann/json.git`
- WHEN parsed
- THEN the system strips `.git` and returns `owner=nlohmann`, `repo=json`

#### Scenario: Unsupported URL

- GIVEN URL `https://gitea.com/owner/repo`
- WHEN `ProviderFactory.from_url(url)` is called
- THEN it raises `ValueError` with "Unsupported repository provider" and exits with code 2

### Requirement: Provider Authentication

Each provider MUST read its own token from environment: GitHub → `GITHUB_TOKEN` (existing, with `gh` CLI fallback), GitLab → `GITLAB_TOKEN`, Bitbucket → `BITBUCKET_APP_PASSWORD`. Missing tokens MUST fall back to anonymous requests with rate-limit warnings.

#### Scenario: GitLab token used

- GIVEN `GITLAB_TOKEN` is set
- WHEN the system fetches from a GitLab repo
- THEN the token is sent as `PRIVATE-TOKEN` header

#### Scenario: Anonymous fallback with warning

- GIVEN no token is set for any provider
- WHEN the system fetches repo metadata
- THEN it attempts anonymous requests and prints a notice if rate-limited

### Requirement: Error Handling

Provider operations MUST raise typed exceptions: `ProviderError` (base), `ProviderAuthError`, `ProviderNotFoundError`, `ProviderRateLimitError`. CLI MUST handle each with a clear user-facing message and appropriate exit code.

#### Scenario: Repo not found on GitLab

- GIVEN a non-existent GitLab URL
- WHEN `fetch_repo()` is called
- THEN `ProviderNotFoundError` is raised and the CLI prints "Repository not found on <provider>" and exits with code 2
