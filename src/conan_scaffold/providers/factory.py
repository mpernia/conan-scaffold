from __future__ import annotations

import logging
import re

from conan_scaffold.providers.base import ProviderNotFoundError
from conan_scaffold.providers.github_provider import GitHubProvider
from conan_scaffold.providers.gitlab_provider import GitLabProvider
from conan_scaffold.providers.bitbucket_provider import BitbucketProvider


logger = logging.getLogger(__name__)

GITHUB_RE = re.compile(
    r"^https?://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?(?:/.*)?$"
)

GITLAB_RE = re.compile(
    r"^https?://gitlab\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?(?:/.*)?$"
)

BITBUCKET_RE = re.compile(
    r"^https?://bitbucket\.org/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?(?:/.*)?$"
)

GENERIC_HOST_RE = re.compile(
    r"^https?://(?P<host>[^/]+)/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?(?:/.*)?$"
)


def parse_repo_url(url: str) -> tuple[str, str, str]:
    """Parse a repository URL into (provider_type, owner, repo).

    Supported providers: github.com, gitlab.com, bitbucket.org.

    Raises:
        ProviderNotFoundError: If the URL does not match a supported provider.
    """
    normalized = url.rstrip("/")
    if normalized.endswith(".git"):
        normalized = normalized[:-4]

    match = GITHUB_RE.match(normalized)
    if match:
        return ("github", match.group("owner"), match.group("repo"))

    match = BITBUCKET_RE.match(normalized)
    if match:
        return ("bitbucket", match.group("owner"), match.group("repo"))

    match = GITLAB_RE.match(normalized)
    if match:
        return ("gitlab", match.group("owner"), match.group("repo"))

    raise ProviderNotFoundError(
        f"Unsupported repository provider: {url}",
        url=url,
    )


class ProviderFactory:
    """Factory for creating provider instances from repository URLs."""

    @staticmethod
    def from_url(url: str, host: str | None = None) -> GitHubProvider | GitLabProvider | BitbucketProvider:
        """Parse a URL and return the appropriate provider instance.

        Args:
            url: The repository URL (e.g. https://github.com/owner/repo).
            host: Optional custom hostname for self-hosted GitLab instances.

        Returns:
            A provider instance matching the URL.

        Raises:
            ProviderNotFoundError: If no provider can handle the URL.
        """
        normalized = url.rstrip("/")
        if normalized.endswith(".git"):
            normalized = normalized[:-4]

        if host:
            match = GENERIC_HOST_RE.match(normalized)
            if match:
                return GitLabProvider(
                    owner=match.group("owner"),
                    repo=match.group("repo"),
                    url=url,
                    host=host,
                )
            raise ProviderNotFoundError(
                f"Could not parse URL for custom host '{host}': {url}",
                url=url,
            )

        match = GITHUB_RE.match(normalized)
        if match:
            return GitHubProvider(
                owner=match.group("owner"),
                repo=match.group("repo"),
                url=url,
            )

        match = BITBUCKET_RE.match(normalized)
        if match:
            return BitbucketProvider(
                owner=match.group("owner"),
                repo=match.group("repo"),
                url=url,
            )

        match = GITLAB_RE.match(normalized)
        if match:
            return GitLabProvider(
                owner=match.group("owner"),
                repo=match.group("repo"),
                url=url,
            )

        raise ProviderNotFoundError(
            f"Unsupported repository provider: {url}",
            url=url,
        )
