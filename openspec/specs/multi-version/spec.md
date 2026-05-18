# multi-version Specification

## Purpose

Scaffold a single recipe directory with multiple versions in `conandata.yml` and `config.yml`, enabling bulk generation from repos with many releases.

## Requirements

### Requirement: Version Selection Flags

The system MUST accept version selection flags on `init`: `--all` (every release), `--since <version>` (releases after a semver boundary), `--versions <csv>` (explicit list), and `--include-prerelease` (include pre-release versions). `--version <ver>` (single version, existing) is mutually exclusive with `--all`, `--since`, and `--versions`.

#### Scenario: --all fetches all releases

- GIVEN a repo with 5 releases
- WHEN the user runs `init <url> --all`
- THEN the system fetches all 5 releases, filters pre-releases (unless `--include-prerelease`), and renders all versions in a single recipe

#### Scenario: --since semver boundary

- GIVEN a repo with releases `1.0.0`, `2.0.0`, `3.0.0`
- WHEN the user runs `init <url> --since 2.0.0`
- THEN the system includes versions `2.0.0` and `3.0.0` (>= boundary)

#### Scenario: --versions explicit list

- GIVEN a repo with many releases
- WHEN the user runs `init <url> --versions 1.0.0,2.0.0`
- THEN the system scaffolds only those two specific versions

#### Scenario: Mutual exclusion enforced

- GIVEN the user runs `init <url> --version 1.0.0 --all`
- WHEN Click parses the arguments
- THEN the CLI prints error "`--version` is mutually exclusive with `--all`, `--since`, `--versions`" and exits with code 2

### Requirement: Pagination Handling

The system MUST paginate through GitHub/GitLab/Bitbucket releases API to fetch ALL releases for `--all`, handling the standard `Link` header or provider-specific pagination tokens.

#### Scenario: 30+ releases pagination

- GIVEN a repo with 45 releases
- WHEN `--all` is requested
- THEN the system fetches all 45 releases across multiple API pages

### Requirement: SHA256 Parallelization

The system MUST calculate SHA256 for multiple source archives using a `ThreadPoolExecutor` to parallelize downloads. Worker count SHOULD default to 4 and be configurable.

#### Scenario: Parallel SHA256 for 5 versions

- GIVEN 5 versions targeted by `--all`
- WHEN the system calculates SHA256
- THEN all 5 archives are downloaded and checksummed concurrently, reducing wall-clock time vs sequential

### Requirement: Semver Sorting and Pre-release Filtering

The system MUST sort versions using semver ordering (descending). Pre-release versions MUST be excluded unless `--include-prerelease` is set.

#### Scenario: Pre-release filtered

- GIVEN releases `1.0.0`, `1.1.0-rc1`, `2.0.0`
- WHEN `--all` is used without `--include-prerelease`
- THEN only `1.0.0` and `2.0.0` are included; `1.1.0-rc1` is excluded

#### Scenario: Pre-release included

- GIVEN the same releases with `--include-prerelease`
- WHEN the flag is set
- THEN all three versions including `1.1.0-rc1` are included

### Requirement: Tag-Only Repo Fallback

If a repo has zero formal releases, the system MUST fall back to listing git tags and treating them as version candidates.

#### Scenario: Tag-only fallback

- GIVEN a repo with no releases but tags `v1.0.0`, `v1.1.0`
- WHEN `--all` is requested
- THEN the system fetches tags via the provider's tags API and uses them as version candidates

### Requirement: Multi-Version Template Output

`conandata.yml.j2` and `config.yml.j2` MUST render multiple version entries under the `sources` and `versions` keys respectively, each with its own URL and SHA256.

#### Scenario: Multi-entry conandata.yml

- GIVEN 2 versions scaffolded with `--all`
- WHEN `conandata.yml` is rendered
- THEN it contains distinct `"1.0.0"` and `"2.0.0"` entries, each with `url` and `sha256`

#### Scenario: Multi-entry config.yml

- GIVEN the same scenario
- WHEN `config.yml` is rendered
- THEN it contains both versions under `versions:`, each with `folder: all`

### Requirement: No Versions Found Error

If no version candidates are found (no releases, no tags), the system MUST exit with code 3 and print "No versions found for this repository".

#### Scenario: Empty repo

- GIVEN a repo with no releases and no tags
- WHEN `--all` is requested
- THEN the system prints "No versions found for this repository" and exits with code 3
