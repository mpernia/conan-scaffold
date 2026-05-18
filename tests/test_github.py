from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import responses

from conan_scaffold.providers.base import (
    AuthError,
    NotFoundError,
    ProviderNotFoundError,
    RateLimitError,
)
from conan_scaffold.providers.github_provider import GitHubProvider


@pytest.fixture
def provider() -> GitHubProvider:
    return GitHubProvider(owner="nlohmann", repo="json", url="https://github.com/nlohmann/json")


class TestGitHubProvider:

    @responses.activate
    def test_get_metadata_success(self, provider, mock_github_repo):
        responses.add(
            responses.GET,
            "https://api.github.com/repos/nlohmann/json",
            json=mock_github_repo,
            status=200,
        )
        info = provider.get_metadata()
        assert info.owner == "nlohmann"
        assert info.name == "json"
        assert info.description == "JSON for Modern C++"
        assert info.homepage == "https://json.nlohmann.me"
        assert info.license_spdx == "MIT"
        assert info.topics == ["json", "parser", "c++", "header-only", "modern-cpp"]
        assert info.default_branch == "develop"
        assert info.stars == 42000

    @responses.activate
    def test_get_metadata_404(self, provider):
        responses.add(
            responses.GET,
            "https://api.github.com/repos/nlohmann/json",
            json={"message": "Not Found"},
            status=404,
        )
        with pytest.raises(NotFoundError):
            provider.get_metadata()

    @responses.activate
    def test_get_metadata_rate_limit(self, provider):
        responses.add(
            responses.GET,
            "https://api.github.com/repos/nlohmann/json",
            body="rate limit exceeded, please wait",
            status=403,
            content_type="text/plain",
        )
        with patch.object(provider, "_try_gh_api", return_value=None):
            with pytest.raises(RateLimitError):
                provider.get_metadata()

    @responses.activate
    def test_get_versions_from_releases(self, provider, mock_github_releases):
        responses.add(
            responses.GET,
            "https://api.github.com/repos/nlohmann/json/releases?per_page=100&page=1",
            json=mock_github_releases,
            status=200,
        )
        versions = provider.get_versions()
        assert len(versions) == 5
        assert versions[0].tag == "v2.0.0-rc1"
        assert versions[0].version == "2.0.0-rc1"
        assert versions[0].is_prerelease is True
        assert versions[1].tag == "v1.1.0"
        assert versions[1].version == "1.1.0"
        assert versions[1].is_prerelease is False

    @responses.activate
    def test_get_versions_falls_back_to_tags(self, provider):
        responses.add(
            responses.GET,
            "https://api.github.com/repos/nlohmann/json/releases?per_page=100&page=1",
            json=[],
            status=200,
        )
        responses.add(
            responses.GET,
            "https://api.github.com/repos/nlohmann/json/tags?per_page=100&page=1",
            json=[{"name": "v1.0.0"}, {"name": "v2.0.0"}],
            status=200,
        )
        versions = provider.get_versions()
        assert len(versions) == 2

    @responses.activate
    def test_file_exists_true(self, provider):
        responses.add(
            responses.GET,
            "https://api.github.com/repos/nlohmann/json/contents/CMakeLists.txt",
            json={"name": "CMakeLists.txt"},
            status=200,
        )
        assert provider.file_exists("CMakeLists.txt") is True

    @responses.activate
    def test_file_exists_false(self, provider):
        responses.add(
            responses.GET,
            "https://api.github.com/repos/nlohmann/json/contents/nonexistent.txt",
            json={"message": "Not Found"},
            status=404,
        )
        assert provider.file_exists("nonexistent.txt") is False

    def test_get_tarball_url(self, provider):
        url = provider.get_tarball_url("3.11.3")
        assert url == "https://github.com/nlohmann/json/archive/refs/tags/v3.11.3.tar.gz"

    def test_get_default_branch(self, provider):
        with patch.object(provider, "_request_with_fallback") as mock_request:
            mock_request.return_value = {"default_branch": "main"}
            assert provider.get_default_branch() == "main"

    def test_get_default_branch_fallback(self, provider):
        with patch.object(provider, "_request_with_fallback") as mock_request:
            mock_request.return_value = {}
            assert provider.get_default_branch() == "main"

    @responses.activate
    def test_pagination(self, provider):
        page1 = [{"tag_name": f"v1.0.{i}", "published_at": "2023-01-01", "prerelease": False, "draft": False} for i in range(100)]
        page2 = [{"tag_name": "v2.0.0", "published_at": "2024-01-01", "prerelease": False, "draft": False}]
        responses.add(
            responses.GET,
            "https://api.github.com/repos/nlohmann/json/releases?per_page=100&page=1",
            json=page1,
            status=200,
        )
        responses.add(
            responses.GET,
            "https://api.github.com/repos/nlohmann/json/releases?per_page=100&page=2",
            json=page2,
            status=200,
        )
        versions = provider.get_versions()
        assert len(versions) == 101
