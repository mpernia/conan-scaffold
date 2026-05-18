from __future__ import annotations

import pytest
import responses

from conan_scaffold.providers.base import ReleaseInfo, RepoInfo
from conan_scaffold.scraper import (
    RepoMetadata,
    calculate_sha256,
    calculate_sha256_many,
    extract_metadata,
    filter_versions,
    is_semver,
    normalize_version,
    parse_releases,
    parse_semver,
    parse_tags,
    pick_latest,
    sort_versions_semver,
)


class TestCoreFunctions:

    def test_normalize_version_with_v(self):
        assert normalize_version("v1.2.3") == "1.2.3"

    def test_normalize_version_without_v(self):
        assert normalize_version("1.2.3") == "1.2.3"

    def test_normalize_version_empty(self):
        assert normalize_version("") == ""

    def test_is_semver_valid(self):
        assert is_semver("v1.2.3") is True
        assert is_semver("1.2.3") is True

    def test_is_semver_invalid(self):
        assert is_semver("v1.2") is False
        assert is_semver("abc") is False
        assert is_semver("1.2.3.4") is False

    def test_parse_semver_standard(self):
        assert parse_semver("1.2.3") == (1, 2, 3)

    def test_parse_semver_missing_minor(self):
        assert parse_semver("1") == (0, 0, 0)

    def test_parse_semver_empty(self):
        assert parse_semver("") == (0, 0, 0)

    def test_parse_semver_large(self):
        assert parse_semver("999.888.777") == (999, 888, 777)


class TestPickLatest:

    def test_pick_latest_basic(self, sample_release_info):
        releases = [
            ReleaseInfo(tag="v1.0.0", version="1.0.0", tarball_url="", published_at="2023-01-01", is_prerelease=False, is_draft=False),
            ReleaseInfo(tag="v2.0.0", version="2.0.0", tarball_url="", published_at="2024-01-01", is_prerelease=False, is_draft=False),
            ReleaseInfo(tag="v1.5.0", version="1.5.0", tarball_url="", published_at="2023-06-01", is_prerelease=False, is_draft=False),
        ]
        latest = pick_latest(releases)
        assert latest is not None
        assert latest.version == "2.0.0"

    def test_pick_latest_skips_prerelease(self):
        releases = [
            ReleaseInfo(tag="v1.0.0", version="1.0.0", tarball_url="", published_at="2023-01-01", is_prerelease=False, is_draft=False),
            ReleaseInfo(tag="v2.0.0-rc1", version="2.0.0-rc1", tarball_url="", published_at="2024-01-01", is_prerelease=True, is_draft=False),
        ]
        latest = pick_latest(releases)
        assert latest is not None
        assert latest.version == "1.0.0"

    def test_pick_latest_empty(self):
        assert pick_latest([]) is None

    def test_pick_latest_all_prerelease(self):
        releases = [
            ReleaseInfo(tag="v1.0.0-rc1", version="1.0.0-rc1", tarball_url="", is_prerelease=True, is_draft=False),
            ReleaseInfo(tag="v2.0.0-beta", version="2.0.0-beta", tarball_url="", is_prerelease=True, is_draft=False),
        ]
        result = pick_latest(releases)
        assert result is None


class TestSortVersions:

    def test_sort_versions_semver_ascending(self):
        releases = [
            ReleaseInfo(version="2.0.0", tag="v2.0.0", tarball_url=""),
            ReleaseInfo(version="1.0.0", tag="v1.0.0", tarball_url=""),
            ReleaseInfo(version="1.5.0", tag="v1.5.0", tarball_url=""),
        ]
        sorted_r = sort_versions_semver(releases)
        versions = [r.version for r in sorted_r]
        assert versions == ["2.0.0", "1.5.0", "1.0.0"]


class TestFilterVersions:

    def test_filter_versions_since(self):
        releases = [
            ReleaseInfo(version="1.0.0", tag="v1.0.0", tarball_url="", is_prerelease=False, is_draft=False),
            ReleaseInfo(version="2.0.0", tag="v2.0.0", tarball_url="", is_prerelease=False, is_draft=False),
            ReleaseInfo(version="3.0.0", tag="v3.0.0", tarball_url="", is_prerelease=False, is_draft=False),
        ]
        filtered = filter_versions(releases, since="2.0.0")
        assert len(filtered) == 2
        assert filtered[0].version == "3.0.0"

    def test_filter_versions_list(self):
        releases = [
            ReleaseInfo(version="1.0.0", tag="v1.0.0", tarball_url="", is_prerelease=False, is_draft=False),
            ReleaseInfo(version="2.0.0", tag="v2.0.0", tarball_url="", is_prerelease=False, is_draft=False),
            ReleaseInfo(version="3.0.0", tag="v3.0.0", tarball_url="", is_prerelease=False, is_draft=False),
        ]
        filtered = filter_versions(releases, versions_list=["1.0.0", "3.0.0"])
        assert len(filtered) == 2
        versions = {r.version for r in filtered}
        assert versions == {"1.0.0", "3.0.0"}

    def test_filter_versions_exclude_prerelease(self):
        releases = [
            ReleaseInfo(version="1.0.0", tag="v1.0.0", tarball_url="", is_prerelease=False, is_draft=False),
            ReleaseInfo(version="2.0.0-rc1", tag="v2.0.0-rc1", tarball_url="", is_prerelease=True, is_draft=False),
        ]
        filtered = filter_versions(releases, include_prerelease=False)
        assert len(filtered) == 1
        assert filtered[0].version == "1.0.0"


class TestParseReleases:

    def test_parse_releases_basic(self, mock_github_releases):
        parsed = parse_releases(mock_github_releases)
        assert len(parsed) == 5
        assert parsed[0].tag == "v2.0.0-rc1"
        assert parsed[0].version == "2.0.0-rc1"
        assert parsed[0].is_prerelease is True

    def test_parse_releases_empty(self):
        assert parse_releases([]) == []


class TestPrereleaseFiltering:

    def test_prerelease_detection(self, mock_github_releases):
        parsed = parse_releases(mock_github_releases)
        prereleases = [r for r in parsed if r.is_prerelease]
        stable = [r for r in parsed if not r.is_prerelease]
        assert len(prereleases) == 2
        assert len(stable) == 3

    def test_parse_tags_prerelease_detection(self):
        tags = [{"name": "v1.0.0-beta1"}]
        result = parse_tags(tags, "owner", "repo")
        assert result[0].is_prerelease is True

    def test_parse_tags_stable(self):
        tags = [{"name": "v1.0.0"}]
        result = parse_tags(tags, "owner", "repo")
        assert result[0].is_prerelease is False


class TestExtractMetadata:

    def test_extract_metadata_with_homepage(self, sample_repo_info):
        metadata = extract_metadata(sample_repo_info)
        assert metadata.name == "json"
        assert metadata.description == "JSON for Modern C++"
        assert metadata.homepage == "https://json.nlohmann.me"
        assert "header-only" in metadata.topics

    def test_extract_metadata_no_homepage(self):
        repo_info = RepoInfo(name="lib", owner="user", description="", topics=[])
        metadata = extract_metadata(repo_info)
        assert "github.com/user/lib" in metadata.homepage

    def test_extract_metadata_default_license(self):
        repo_info = RepoInfo(name="lib", owner="user", description="", topics=[], license_spdx="")
        metadata = extract_metadata(repo_info)
        assert metadata.license_spdx == "MIT"


class TestCalculateSha256:

    @responses.activate
    def test_calculate_sha256_success(self):
        responses.add(
            responses.GET,
            "https://example.com/file.tar.gz",
            body=b"hello world",
            status=200,
            stream=True,
        )
        sha = calculate_sha256("https://example.com/file.tar.gz")
        expected = "b94d27b9934d3e08a52e52d7da7dabfac484efe37a5380ee9088f7ace2efcde9"
        assert sha == expected

    @responses.activate
    def test_calculate_sha256_404(self):
        responses.add(
            responses.GET,
            "https://example.com/missing.tar.gz",
            body="Not Found",
            status=404,
        )
        with pytest.raises(Exception):
            calculate_sha256("https://example.com/missing.tar.gz")
