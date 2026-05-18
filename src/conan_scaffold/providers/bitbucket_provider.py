from __future__ import annotations

import logging
import os
from typing import Any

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


class BitbucketProvider(RepoProvider):
    """Provider implementation for bitbucket.org repositories.

    Auth: BITBUCKET_USERNAME + BITBUCKET_APP_PASSWORD → Basic Auth.
    No releases API — uses refs/tags instead.
    """

    def __init__(self, owner: str, repo: str, url: str) -> None:
        super().__init__(owner, repo, url)
        self.api_base = "https://api.bitbucket.org/2.0"
        self._session: requests.Session | None = None

    def _get_session(self) -> requests.Session:
        if self._session is None:
            self._session = requests.Session()
            auth = self._build_auth()
            if auth:
                self._session.auth = auth
        return self._session

    def _build_auth(self) -> tuple[str, str] | None:
        username = os.environ.get("BITBUCKET_USERNAME")
        app_password = os.environ.get("BITBUCKET_APP_PASSWORD")
        if username and app_password:
            return (username, app_password)
        return None

    def _request(self, endpoint: str) -> Any:
        session = self._get_session()
        url = f"{self.api_base}{endpoint}"
        logger.debug(f"Bitbucket API request: {url}")
        resp = session.get(url)

        if resp.status_code == 200:
            return resp.json()

        if resp.status_code == 404:
            raise NotFoundError(f"Resource not found at {endpoint}")

        if resp.status_code == 403:
            raise RateLimitError(f"Bitbucket API rate limit exceeded for {endpoint}")

        if resp.status_code == 401:
            raise AuthError(f"Authentication failed for {endpoint}")

        resp.raise_for_status()
        return resp.json()

    def _paginate(self, endpoint: str) -> list[dict]:
        items: list[dict] = []
        url = f"{self.api_base}{endpoint}"
        session = self._get_session()

        while url:
            logger.debug(f"Bitbucket paginated request: {url}")
            resp = session.get(url)
            if resp.status_code == 200:
                data = resp.json()
                items.extend(data.get("values", []))
                next_link = data.get("next")
                if next_link:
                    url = next_link
                else:
                    break
            else:
                resp.raise_for_status()
                break

        return items

    def get_metadata(self) -> RepoInfo:
        data = self._request(f"/repositories/{self.owner}/{self.repo}")
        owner_data = data.get("owner", {})
        owner_name = owner_data.get("username", self.owner)

        topics: list[str] = []
        if data.get("language"):
            topics.append(data["language"].lower())

        license_spdx: str | None = None
        license_data = data.get("license")
        if license_data:
            license_spdx = license_data.get("key") or license_data.get("name")

        return RepoInfo(
            name=self.repo,
            owner=owner_name,
            description=data.get("description") or "",
            homepage=data.get("website"),
            topics=topics,
            license_spdx=license_spdx,
            default_branch=data.get("mainbranch", {}).get("name", "main"),
            stars=data.get("has_issues", False) and 0 or 0,
        )

    def get_versions(self) -> list[ReleaseInfo]:
        tags = self._fetch_tags()
        return self._parse_tags(tags)

    def _fetch_tags(self) -> list[dict]:
        try:
            return self._paginate(f"/repositories/{self.owner}/{self.repo}/refs/tags")
        except (NotFoundError, requests.RequestException) as e:
            logger.warning(f"Failed to fetch tags: {e}")
            return []

    def _parse_tags(self, tags: list[dict]) -> list[ReleaseInfo]:
        result: list[ReleaseInfo] = []
        for tag in tags:
            name = tag.get("name", "")
            version = name.lstrip("v")
            tarball_url = self._build_tarball_url(name)
            target = tag.get("target", {})
            date_str = target.get("date", "") if isinstance(target, dict) else ""
            result.append(ReleaseInfo(
                version=version,
                tag=name,
                tarball_url=tarball_url,
                published_at=date_str,
            ))
        return result

    def _build_tarball_url(self, tag: str) -> str:
        return f"https://bitbucket.org/{self.owner}/{self.repo}/get/{tag}.tar.gz"

    def get_tarball_url(self, version: str) -> str:
        return self._build_tarball_url(f"v{version}")

    def get_default_branch(self) -> str:
        data = self._request(f"/repositories/{self.owner}/{self.repo}")
        branch = data.get("mainbranch", {})
        return branch.get("name", "main")

    def file_exists(self, path: str) -> bool:
        try:
            self._request(f"/repositories/{self.owner}/{self.repo}/src/{self.get_default_branch()}/{path}")
            return True
        except NotFoundError:
            return False
        except (NotFoundError, requests.RequestException) as e:
            logger.debug(f"file_exists check failed for {path}: {e}")
            return False
