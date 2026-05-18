from __future__ import annotations

from unittest.mock import patch

import pytest
import responses

from conan_scaffold.providers.base import (
    AuthError,
    NotFoundError,
    ProviderError,
    ProviderNotFoundError,
    RateLimitError,
)
from conan_scaffold.providers.factory import ProviderFactory, parse_repo_url
from conan_scaffold.providers.github_provider import GitHubProvider
from conan_scaffold.providers.gitlab_provider import GitLabProvider
from conan_scaffold.providers.bitbucket_provider import BitbucketProvider


class TestProviderFactory:

    def test_factory_github_url(self):
        provider = ProviderFactory.from_url("https://github.com/nlohmann/json")
        assert isinstance(provider, GitHubProvider)
        assert provider.owner == "nlohmann"
        assert provider.repo == "json"

    def test_factory_gitlab_url(self):
        provider = ProviderFactory.from_url("https://gitlab.com/gitlab-org/gitlab")
        assert isinstance(provider, GitLabProvider)

    def test_factory_bitbucket_url(self):
        provider = ProviderFactory.from_url("https://bitbucket.org/owner/repo")
        assert isinstance(provider, BitbucketProvider)

    def test_factory_invalid_url(self):
        with pytest.raises(ProviderNotFoundError, match="Unsupported repository provider"):
            ProviderFactory.from_url("https://example.com/owner/repo")

    def test_factory_gitlab_with_host_param(self):
        provider = ProviderFactory.from_url(
            "https://gitlab.example.com/owner/repo", host="gitlab.example.com"
        )
        assert isinstance(provider, GitLabProvider)


class TestParseRepoUrl:

    def test_parse_github(self):
        result = parse_repo_url("https://github.com/nlohmann/json")
        assert result[0] == "github"
        assert result[1] == "nlohmann"
        assert result[2] == "json"

    def test_parse_bitbucket(self):
        result = parse_repo_url("https://bitbucket.org/owner/repo")
        assert result[0] == "bitbucket"
        assert result[1] == "owner"
        assert result[2] == "repo"

    def test_parse_invalid(self):
        with pytest.raises(ProviderNotFoundError, match="Unsupported repository provider"):
            parse_repo_url("https://example.com/owner/repo")

    def test_parse_github_with_git_suffix(self):
        result = parse_repo_url("https://github.com/nlohmann/json.git")
        assert result[0] == "github"
        assert result[1] == "nlohmann"
        assert result[2] == "json"

    def test_parse_github_with_trailing_slash(self):
        result = parse_repo_url("https://github.com/nlohmann/json/")
        assert result[0] == "github"
        assert result[1] == "nlohmann"
        assert result[2] == "json"


class TestProviderErrors:

    def test_provider_error_base(self):
        error = ProviderError("test error")
        assert str(error) == "test error"

    def test_provider_not_found_error(self):
        error = ProviderNotFoundError("not found", url="https://example.com")
        assert str(error) == "not found"
        assert error.url == "https://example.com"

    def test_auth_error(self):
        error = AuthError("auth failed", provider="github")
        assert str(error) == "auth failed"
        assert error.provider == "github"

    def test_rate_limit_error(self):
        error = RateLimitError("rate limited", reset_time=12345)
        assert str(error) == "rate limited"
        assert error.reset_time == 12345

    def test_not_found_error(self):
        error = NotFoundError("not found", path="/some/path")
        assert error.path == "/some/path"


class TestGitLabProvider:

    @responses.activate
    def test_get_metadata_success(self):
        provider = GitLabProvider(owner="nlohmann", repo="json", url="https://gitlab.com/nlohmann/json")
        responses.add(
            responses.GET,
            "https://gitlab.com/api/v4/projects/nlohmann%2Fjson",
            json={
                "id": 1,
                "path": "json",
                "namespace": {"path": "nlohmann"},
                "description": "JSON Library",
                "web_url": "https://gitlab.com/nlohmann/json",
                "topics": ["json", "c++"],
                "default_branch": "main",
                "star_count": 100,
            },
            status=200,
        )
        info = provider.get_metadata()
        assert info.owner == "nlohmann"
        assert info.name == "json"
        assert info.description == "JSON Library"

    @responses.activate
    def test_get_metadata_404(self):
        provider = GitLabProvider(owner="nonexistent", repo="repo", url="https://gitlab.com/nonexistent/repo")
        responses.add(
            responses.GET,
            "https://gitlab.com/api/v4/projects/nonexistent%2Frepo",
            json={"message": "Not Found"},
            status=404,
        )
        with pytest.raises(NotFoundError):
            provider.get_metadata()

    @responses.activate
    def test_get_versions(self):
        provider = GitLabProvider(owner="nlohmann", repo="json", url="https://gitlab.com/nlohmann/json")
        responses.add(
            responses.GET,
            "https://gitlab.com/api/v4/projects/nlohmann%2Fjson/releases?per_page=100&page=1",
            json=[
                {
                    "tag_name": "v1.0.0",
                    "released_at": "2024-01-01T00:00:00Z",
                    "assets": {"sources": [{"format": "tar.gz", "url": "https://gitlab.com/nlohmann/json/-/archive/v1.0.0/archive.tar.gz"}]},
                }
            ],
            status=200,
        )
        versions = provider.get_versions()
        assert len(versions) == 1

    def test_auth_token(self):
        with patch.dict("os.environ", {"GITLAB_TOKEN": "test-token"}):
            provider = GitLabProvider(owner="x", repo="y", url="https://gitlab.com/x/y")
            session = provider._get_session()
            assert session.headers.get("PRIVATE-TOKEN") == "test-token"

    def test_auth_anonymous(self):
        with patch.dict("os.environ", {}, clear=True):
            provider = GitLabProvider(owner="x", repo="y", url="https://gitlab.com/x/y")
            session = provider._get_session()
            assert "PRIVATE-TOKEN" not in session.headers

    def test_get_tarball_url(self):
        provider = GitLabProvider(owner="nlohmann", repo="json", url="https://gitlab.com/nlohmann/json")
        url = provider.get_tarball_url("1.0.0")
        assert "v1.0.0" in url

    def test_get_default_branch(self):
        provider = GitLabProvider(owner="x", repo="y", url="https://gitlab.com/x/y")
        with patch.object(provider, "_request") as mock_request:
            mock_request.return_value = {"default_branch": "develop"}
            assert provider.get_default_branch() == "develop"


class TestBitbucketProvider:

    @responses.activate
    def test_get_metadata_success(self):
        provider = BitbucketProvider(owner="atlassian", repo="python-bitbucket", url="https://bitbucket.org/atlassian/python-bitbucket")
        responses.add(
            responses.GET,
            "https://api.bitbucket.org/2.0/repositories/atlassian/python-bitbucket",
            json={
                "slug": "python-bitbucket",
                "owner": {"username": "atlassian"},
                "description": "Bitbucket Python SDK",
                "website": "https://bitbucket.org/atlassian/python-bitbucket",
                "mainbranch": {"name": "main"},
            },
            status=200,
        )
        info = provider.get_metadata()
        assert info.owner == "atlassian"
        assert info.name == "python-bitbucket"
        assert info.description == "Bitbucket Python SDK"

    @responses.activate
    def test_get_metadata_404(self):
        provider = BitbucketProvider(owner="nonexistent", repo="repo", url="https://bitbucket.org/nonexistent/repo")
        responses.add(
            responses.GET,
            "https://api.bitbucket.org/2.0/repositories/nonexistent/repo",
            json={"error": {"message": "Not Found"}},
            status=404,
        )
        with pytest.raises(NotFoundError):
            provider.get_metadata()

    @responses.activate
    def test_get_versions_uses_tags(self):
        provider = BitbucketProvider(owner="atlassian", repo="python-bitbucket", url="https://bitbucket.org/atlassian/python-bitbucket")
        responses.add(
            responses.GET,
            "https://api.bitbucket.org/2.0/repositories/atlassian/python-bitbucket/refs/tags",
            json={
                "values": [
                    {"name": "v1.0.0", "target": {"date": "2024-01-01T00:00:00Z"}},
                    {"name": "v2.0.0-rc1", "target": {"date": "2024-06-01T00:00:00Z"}},
                ]
            },
            status=200,
        )
        versions = provider.get_versions()
        assert len(versions) == 2
        assert versions[0].version == "1.0.0"
        assert versions[1].version == "2.0.0-rc1"

    def test_auth_credentials(self):
        with patch.dict("os.environ", {"BITBUCKET_USERNAME": "user", "BITBUCKET_APP_PASSWORD": "pass"}):
            provider = BitbucketProvider(owner="x", repo="y", url="https://bitbucket.org/x/y")
            session = provider._get_session()
            assert session.auth == ("user", "pass")

    def test_auth_anonymous(self):
        with patch.dict("os.environ", {}, clear=True):
            provider = BitbucketProvider(owner="x", repo="y", url="https://bitbucket.org/x/y")
            session = provider._get_session()
            assert session.auth is None

    def test_get_tarball_url(self):
        provider = BitbucketProvider(owner="atlassian", repo="python-bitbucket", url="https://bitbucket.org/atlassian/python-bitbucket")
        url = provider.get_tarball_url("1.0.0")
        assert url == "https://bitbucket.org/atlassian/python-bitbucket/get/v1.0.0.tar.gz"

    def test_file_exists_true(self):
        provider = BitbucketProvider(owner="x", repo="y", url="https://bitbucket.org/x/y")
        with patch.object(provider, "_request") as mock_request:
            mock_request.return_value = {"type": "commit_file"}
            assert provider.file_exists("README.md") is True

    def test_file_exists_false(self):
        provider = BitbucketProvider(owner="x", repo="y", url="https://bitbucket.org/x/y")
        with patch.object(provider, "_request") as mock_request:
            mock_request.side_effect = NotFoundError("not found")
            assert provider.file_exists("nope.txt") is False
