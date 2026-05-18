"""Backward-compatibility re-exports for the original github.py module.

All provider implementation has moved to conan_scaffold.providers.
This module re-exports the public API so existing code continues to work.
"""

from conan_scaffold.providers.base import RepoInfo, ReleaseInfo
from conan_scaffold.providers.factory import ProviderFactory, parse_repo_url
from conan_scaffold.providers.github_provider import GitHubProvider

__all__ = [
    "RepoInfo",
    "ReleaseInfo",
    "GitHubProvider",
    "ProviderFactory",
    "parse_repo_url",
]
