from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


logger = logging.getLogger(__name__)


class ProviderError(Exception):
    """Base exception for all provider-related errors."""

    def __init__(self, message: str, original: Exception | None = None) -> None:
        super().__init__(message)
        self.original = original


class ProviderNotFoundError(ProviderError):
    """Raised when the repository or provider cannot be found."""

    def __init__(self, message: str, url: str | None = None) -> None:
        super().__init__(message)
        self.url = url


class AuthError(ProviderError):
    """Raised when authentication fails."""

    def __init__(self, message: str, provider: str = "") -> None:
        super().__init__(message)
        self.provider = provider


class RateLimitError(ProviderError):
    """Raised when the API rate limit is exceeded."""""

    def __init__(self, message: str, reset_time: int = 0) -> None:
        super().__init__(message)
        self.reset_time = reset_time


class NotFoundError(ProviderError):
    """Raised when a specific resource is not found (file, release, etc.)."""

    def __init__(self, message: str, path: str = "") -> None:
        super().__init__(message)
        self.path = path


@dataclass
class RepoInfo:
    """Repository metadata returned by a provider."""

    name: str
    owner: str
    description: str
    homepage: str | None = None
    topics: list[str] = field(default_factory=list)
    license_spdx: str | None = None
    default_branch: str = "main"
    stars: int = 0


@dataclass
class ReleaseInfo:
    """A single release or tag from a repository."""

    version: str
    tag: str
    tarball_url: str
    is_prerelease: bool = False
    is_draft: bool = False
    published_at: str = ""


class RepoProvider(ABC):
    """Abstract base class for repository providers.

    Each provider implementation (GitHub, GitLab, Bitbucket) must implement
    all abstract methods to provide a uniform interface for metadata scraping.
    """

    def __init__(self, owner: str, repo: str, url: str) -> None:
        self.owner = owner
        self.repo = repo
        self.url = url

    @abstractmethod
    def get_metadata(self) -> RepoInfo:
        """Fetch repository metadata (description, topics, license, etc.)."""

    @abstractmethod
    def get_versions(self) -> list[ReleaseInfo]:
        """Fetch releases, falling back to tags if no releases exist."""

    @abstractmethod
    def get_tarball_url(self, version: str) -> str:
        """Build the tarball download URL for a given version/tag."""

    @abstractmethod
    def get_default_branch(self) -> str:
        """Get the repository default branch name."""

    @abstractmethod
    def file_exists(self, path: str) -> bool:
        """Check if a file exists at the given path in the repository root."""
