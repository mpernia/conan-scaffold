from __future__ import annotations

import logging
import os
from typing import Any
from urllib.parse import quote

import requests

from conan_scaffold.providers.base import (
    AuthError,
    NotFoundError,
    RateLimitError,
    ReleaseInfo,
    RepoInfo,
    RepoProvider,
)


logger = logging.getLogger(__name__)


class GitLabProvider(RepoProvider):
    """Provider implementation for gitlab.com (and self-hosted GitLab) repositories.

    Auth: GITLAB_TOKEN env var → anonymous (with rate-limit notice).
    """

    def __init__(self, owner: str, repo: str, url: str, host: str | None = None) -> None:
        super().__init__(owner, repo, url)
        self.host = host or "gitlab.com"
        self.api_base = f"https://{self.host}/api/v4"
        self._session: requests.Session | None = None

    @property
    def _project_path_encoded(self) -> str:
        return quote(f"{self.owner}/{self.repo}", safe="")

    def _get_session(self) -> requests.Session:
        if self._session is None:
            self._session = requests.Session()
            headers = self._build_headers()
            if headers:
                self._session.headers.update(headers)
        return self._session

    def _build_headers(self) -> dict[str, str]:
        token = os.environ.get("GITLAB_TOKEN")
        if token:
            return {"PRIVATE-TOKEN": token}
        return {}

    def _request(self, endpoint: str) -> Any:
        session = self._get_session()
        url = f"{self.api_base}{endpoint}"
        logger.debug(f"GitLab API request: {url}")
        resp = session.get(url)

        if resp.status_code == 200:
            return resp.json()

        if resp.status_code == 404:
            raise NotFoundError(f"Resource not found at {endpoint}")

        if resp.status_code == 403:
            raise RateLimitError(f"GitLab API rate limit exceeded for {endpoint}")

        if resp.status_code == 401:
            raise AuthError(f"Authentication failed for {endpoint}")

        resp.raise_for_status()
        return resp.json()

    def _paginate(self, endpoint: str) -> list[dict]:
        items: list[dict] = []
        url = f"{self.api_base}{endpoint}"
        page = 1
        per_page = 100

        while True:
            paginated_url = f"{url}&per_page={per_page}&page={page}" if "?" in url else f"{url}?per_page={per_page}&page={page}"
            session = self._get_session()
            logger.debug(f"GitLab paginated request: {paginated_url}")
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
                resp.raise_for_status()
                break

        return items

    def get_metadata(self) -> RepoInfo:
        data = self._request(f"/projects/{self._project_path_encoded}")
        topics: list[str] = []
        if data.get("topics"):
            topics = data["topics"]
        tag_list = data.get("tag_list", [])
        if tag_list:
            topics.extend(tag_list)

        license_spdx: str | None = None
        if data.get("license"):
            license_spdx = data["license"].get("spdx_id") or data["license"].get("name")

        return RepoInfo(
            name=self.repo,
            owner=self.owner,
            description=data.get("description") or "",
            homepage=data.get("web_url"),
            topics=list(set(topics)),
            license_spdx=license_spdx,
            default_branch=data.get("default_branch", "main"),
            stars=data.get("star_count", 0),
        )

    def get_versions(self) -> list[ReleaseInfo]:
        try:
            releases = self._paginate(f"/projects/{self._project_path_encoded}/releases")
        except (NotFoundError, requests.RequestException):
            releases = []

        if releases:
            return self._parse_releases(releases)

        tags = self._fetch_tags()
        return self._parse_tags(tags)

    def _fetch_tags(self) -> list[dict]:
        try:
            return self._paginate(f"/projects/{self._project_path_encoded}/repository/tags")
        except (NotFoundError, requests.RequestException) as e:
            logger.warning(f"Failed to fetch tags: {e}")
            return []

    def _parse_releases(self, releases: list[dict]) -> list[ReleaseInfo]:
        result: list[ReleaseInfo] = []
        for rel in releases:
            tag = rel.get("tag_name", "")
            version = tag.lstrip("v")
            assets = rel.get("assets", {})
            sources = assets.get("sources", [])
            tarball_url = ""
            for src in sources:
                if src.get("format") == "tar.gz" or src.get("url", "").endswith(".tar.gz"):
                    tarball_url = src.get("url", "")
                    break
            if not tarball_url:
                tarball_url = self._build_tarball_url(tag)

            result.append(ReleaseInfo(
                version=version,
                tag=tag,
                tarball_url=tarball_url,
                is_prerelease=rel.get("upcoming_release", False),
                published_at=rel.get("released_at", ""),
            ))
        return result

    def _parse_tags(self, tags: list[dict]) -> list[ReleaseInfo]:
        result: list[ReleaseInfo] = []
        for tag in tags:
            name = tag.get("name", "")
            version = name.lstrip("v")
            tarball_url = self._build_tarball_url(name)
            result.append(ReleaseInfo(
                version=version,
                tag=name,
                tarball_url=tarball_url,
            ))
        return result

    def _build_tarball_url(self, tag: str) -> str:
        return f"https://{self.host}/{self.owner}/{self.repo}/-/archive/{tag}/{self.repo}-{tag}.tar.gz"

    def get_tarball_url(self, version: str) -> str:
        return self._build_tarball_url(f"v{version}")

    def get_default_branch(self) -> str:
        data = self._request(f"/projects/{self._project_path_encoded}")
        return data.get("default_branch", "main")

    def file_exists(self, path: str) -> bool:
        try:
            encoded_path = quote(path, safe="")
            self._request(f"/projects/{self._project_path_encoded}/repository/files/{encoded_path}")
            return True
        except NotFoundError:
            return False
        except (NotFoundError, requests.RequestException) as e:
            logger.debug(f"file_exists check failed for {path}: {e}")
            return False
