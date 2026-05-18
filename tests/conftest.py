from __future__ import annotations

import json
from pathlib import Path

import pytest

from conan_scaffold.providers.base import ReleaseInfo, RepoInfo


@pytest.fixture
def sample_repo_info() -> RepoInfo:
    return RepoInfo(
        name="json",
        owner="nlohmann",
        description="JSON for Modern C++",
        homepage="https://json.nlohmann.me",
        topics=["json", "parser", "c++", "header-only", "modern-cpp"],
        license_spdx="MIT",
        default_branch="develop",
        stars=42000,
    )


@pytest.fixture
def sample_release_info() -> ReleaseInfo:
    return ReleaseInfo(
        tag="v3.11.3",
        version="3.11.3",
        tarball_url="https://api.github.com/repos/nlohmann/json/tarball/v3.11.3",
        is_prerelease=False,
        is_draft=False,
        published_at="2024-03-01T10:00:00Z",
    )


@pytest.fixture
def valid_recipe_dir() -> Path:
    return Path(__file__).parent / "fixtures" / "valid_recipe"


@pytest.fixture
def invalid_recipe_dir() -> Path:
    return Path(__file__).parent / "fixtures" / "invalid_recipe"


@pytest.fixture
def mock_github_releases() -> list[dict]:
    path = Path(__file__).parent / "fixtures" / "github_releases.json"
    with open(path) as f:
        return json.load(f)


@pytest.fixture
def mock_github_repo() -> dict:
    path = Path(__file__).parent / "fixtures" / "github_repo.json"
    with open(path) as f:
        return json.load(f)
