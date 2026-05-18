from __future__ import annotations

import json
import logging
import os
import subprocess
from typing import Any

import requests

from conan_scaffold.providers.base import (
    AuthError,
    NotFoundError,
    ProviderError,
    RateLimitError,
    ReleaseInfo,
    RepoInfo,
    RepoProvider,
)


logger = logging.getLogger(__name__)


class GitHubProvider(RepoProvider):
    """Provider implementation for github.com repositories.

    Auth cascade: GITHUB_TOKEN env var → gh api subprocess → anonymous.
    """

    def __init__(self, owner: str, repo: str, url: str) -> None:
        super().__init__(owner, repo, url)
        self.api_base = "https://api.github.com"
        self._session: requests.Session | None = None

    def _get_session(self) -> requests.Session:
        if self._session is None:
            self._session = requests.Session()
            headers = self._build_headers()
            if headers:
                self._session.headers.update(headers)
        return self._session

    def _build_headers(self) -> dict[str, str]:
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            return {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github.v3+json"}
        return {"Accept": "application/vnd.github.v3+json"}

    def _request(self, endpoint: str) -> Any:
        session = self._get_session()
        url = f"{self.api_base}{endpoint}"
        logger.debug(f"GitHub API request: {url}")
        resp = session.get(url)

        if resp.status_code == 200:
            return resp.json()

        if resp.status_code == 404:
            raise NotFoundError(f"Resource not found at {endpoint}")

        if resp.status_code == 403:
            if "rate limit" in resp.text.lower():
                raise RateLimitError(f"GitHub API rate limit exceeded for {endpoint}")
            raise AuthError(f"Forbidden: {endpoint}")

        if resp.status_code == 401:
            raise AuthError(f"Authentication failed for {endpoint}")

        resp.raise_for_status()
        return resp.json()

    def _request_with_fallback(self, endpoint: str) -> Any:
        session = self._get_session()
        url = f"{self.api_base}{endpoint}"
        logger.debug(f"GitHub API request (with fallback): {url}")
        resp = session.get(url)

        if resp.status_code == 200:
            return resp.json()

        if resp.status_code == 404:
            raise NotFoundError(f"Resource not found at {endpoint}")

        if resp.status_code in (401, 403) and not os.environ.get("GITHUB_TOKEN"):
            result = self._try_gh_api(endpoint)
            if result is not None:
                return result

            if resp.status_code == 403 and "rate limit" in resp.text.lower():
                raise RateLimitError(f"GitHub API rate limit exceeded for {endpoint}")

        if resp.status_code == 401:
            raise AuthError(f"Authentication failed for {endpoint}")

        resp.raise_for_status()
        return resp.json()

    def _try_gh_api(self, endpoint: str) -> Any:
        try:
            result = subprocess.run(
                ["gh", "api", endpoint],
                capture_output=True,
                text=True,
                check=True,
                timeout=30,
            )
            return json.loads(result.stdout)
        except FileNotFoundError:
            logger.debug("gh CLI not found, skipping fallback")
        except subprocess.CalledProcessError as e:
            logger.debug(f"gh api failed: {e.stderr}")
        except json.JSONDecodeError as e:
            logger.debug(f"gh api returned invalid JSON: {e}")
        return None

    def _paginate(self, endpoint: str) -> list[dict]:
        items: list[dict] = []
        url = f"{self.api_base}{endpoint}"
        page = 1
        per_page = 100

        while True:
            paginated_url = f"{url}&per_page={per_page}&page={page}" if "?" in url else f"{url}?per_page={per_page}&page={page}"
            session = self._get_session()
            logger.debug(f"GitHub paginated request: {paginated_url}")
            resp = session.get(paginated_url)

            if resp.status_code == 200:
                data = resp.json()
                if not data:
                    break
                items.extend(data)
                if len(data) < per_page:
                    break
                page += 1
            else:
                if resp.status_code in (401, 403) and not os.environ.get("GITHUB_TOKEN"):
                    gh_data = self._try_gh_api(f"{endpoint}?per_page={per_page}")
                    if gh_data is not None:
                        items.extend(gh_data if isinstance(gh_data, list) else [gh_data])
                        if len(gh_data) < per_page:
                            break
                        page += 1
                        continue
                resp.raise_for_status()
                break

        return items

    def get_metadata(self) -> RepoInfo:
        data = self._request_with_fallback(f"/repos/{self.owner}/{self.repo}")
        license_spdx: str | None = None
        if data.get("license"):
            license_spdx = data["license"].get("spdx_id")

        return RepoInfo(
            name=self.repo,
            owner=self.owner,
            description=data.get("description") or "",
            homepage=data.get("homepage"),
            topics=data.get("topics", []),
            license_spdx=license_spdx,
            default_branch=data.get("default_branch", "main"),
            stars=data.get("stargazers_count", 0),
        )

    def get_versions(self) -> list[ReleaseInfo]:
        try:
            releases = self._paginate(f"/repos/{self.owner}/{self.repo}/releases")
        except (ProviderError, requests.RequestException):
            releases = []

        if releases:
            return self._parse_releases(releases)

        tags = self._fetch_tags()
        return self._parse_tags(tags)

    def _fetch_tags(self) -> list[dict]:
        try:
            return self._paginate(f"/repos/{self.owner}/{self.repo}/tags")
        except (ProviderError, requests.RequestException) as e:
            logger.warning(f"Failed to fetch tags: {e}")
            return []

    def _parse_releases(self, releases: list[dict]) -> list[ReleaseInfo]:
        result: list[ReleaseInfo] = []
        for rel in releases:
            tag = rel.get("tag_name", "")
            version = tag.lstrip("v")
            tarball_url = rel.get("tarball_url") or self._build_tarball_url(tag)
            result.append(ReleaseInfo(
                version=version,
                tag=tag,
                tarball_url=tarball_url,
                is_prerelease=rel.get("prerelease", False),
                is_draft=rel.get("draft", False),
                published_at=rel.get("published_at", ""),
            ))
        return result

    def _parse_tags(self, tags: list[dict]) -> list[ReleaseInfo]:
        result: list[ReleaseInfo] = []
        for tag in tags:
            ref = tag.get("name", "")
            if isinstance(tag, dict) and "name" in tag:
                name = tag["name"]
            else:
                name = ref
            version = name.lstrip("v")
            tarball_url = self._build_tarball_url(name)
            result.append(ReleaseInfo(
                version=version,
                tag=name,
                tarball_url=tarball_url,
            ))
        return result

    def _build_tarball_url(self, tag: str) -> str:
        return f"https://github.com/{self.owner}/{self.repo}/archive/refs/tags/{tag}.tar.gz"

    def get_tarball_url(self, version: str) -> str:
        return self._build_tarball_url(f"v{version}")

    def get_default_branch(self) -> str:
        data = self._request_with_fallback(f"/repos/{self.owner}/{self.repo}")
        return data.get("default_branch", "main")

    def file_exists(self, path: str) -> bool:
        try:
            self._request_with_fallback(f"/repos/{self.owner}/{self.repo}/contents/{path}")
            return True
        except NotFoundError:
            return False
        except (ProviderError, requests.RequestException) as e:
            logger.debug(f"file_exists check failed for {path}: {e}")
            return False
