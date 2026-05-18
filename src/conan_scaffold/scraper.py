"""Metadata extraction and release parsing for GitHub repositories."""

from __future__ import annotations

import hashlib
import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any

import requests

from conan_scaffold.providers.base import ReleaseInfo, RepoInfo

logger = logging.getLogger(__name__)

SEMVER_PATTERN = re.compile(r"^v?\d+\.\d+\.\d+$")
PRERELEASE_TAG_PATTERN = re.compile(r"(?:alpha|beta|rc|pre|dev)", re.IGNORECASE)


@dataclass
class RepoMetadata:
    name: str = ""
    description: str = ""
    homepage: str | None = None
    topics: list[str] = field(default_factory=list)
    license_spdx: str = ""


def normalize_version(tag: str) -> str:
    return tag.lstrip("v")


def is_semver(tag: str) -> bool:
    return bool(SEMVER_PATTERN.match(tag))


def parse_releases(releases: list[dict[str, Any]]) -> list[ReleaseInfo]:
    parsed: list[ReleaseInfo] = []
    for item in releases:
        tag = item.get("tag_name", "")
        parsed.append(
            ReleaseInfo(
                tag=tag,
                version=normalize_version(tag),
                published_at=item.get("published_at", ""),
                is_prerelease=item.get("prerelease", False),
                is_draft=item.get("draft", False),
                tarball_url=item.get("tarball_url") or "",
            )
        )
    return parsed


def pick_latest(releases: list[ReleaseInfo]) -> ReleaseInfo | None:
    stable = [r for r in releases if not r.is_prerelease and is_semver(r.tag)]
    if not stable:
        return None
    stable.sort(key=lambda r: r.published_at if r.published_at else "")
    return stable[-1]


def parse_semver(version_str: str) -> tuple[int, int, int]:
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)", version_str)
    if not m:
        return (0, 0, 0)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def sort_versions_semver(releases: list[ReleaseInfo], descending: bool = True) -> list[ReleaseInfo]:

    def _sort_key(r: ReleaseInfo) -> tuple[int, int, int]:
        return parse_semver(r.version)

    return sorted(releases, key=_sort_key, reverse=descending)


def filter_versions(
    releases: list[ReleaseInfo],
    since: str | None = None,
    versions_list: list[str] | None = None,
    include_prerelease: bool = False,
) -> list[ReleaseInfo]:
    filtered: list[ReleaseInfo] = []

    for r in releases:
        if not include_prerelease and r.is_prerelease:
            continue
        if since:
            since_parsed = parse_semver(since)
            v_parsed = parse_semver(r.version)
            if v_parsed < since_parsed:
                continue
        if versions_list:
            normalized = normalize_version(r.version)
            if normalized not in versions_list and r.version not in versions_list:
                continue
        filtered.append(r)

    return sort_versions_semver(filtered)


def calculate_sha256_many(urls: list[str], max_workers: int = 4) -> dict[str, str]:
    results: dict[str, str] = {}

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_url = {executor.submit(calculate_sha256, url): url for url in urls}
        for future in as_completed(future_to_url):
            url = future_to_url[future]
            try:
                results[url] = future.result()
            except Exception as exc:
                logger.warning("Failed to calculate SHA256 for %s: %s", url, exc)
                results[url] = ""

    return results


def parse_tags(
    tags: list[dict[str, Any]], owner: str, repo: str
) -> list[ReleaseInfo]:
    parsed: list[ReleaseInfo] = []
    for item in tags:
        tag = item.get("name", "")
        parsed.append(
            ReleaseInfo(
                tag=tag,
                version=normalize_version(tag),
                is_prerelease=bool(PRERELEASE_TAG_PATTERN.search(tag)),
                is_draft=False,
                tarball_url=f"https://github.com/{owner}/{repo}/archive/refs/tags/{tag}.tar.gz",
            )
        )
    return parsed


def extract_metadata(repo_info: RepoInfo) -> RepoMetadata:
    homepage = repo_info.homepage or f"https://github.com/{repo_info.owner}/{repo_info.name}"
    return RepoMetadata(
        name=repo_info.name,
        description=repo_info.description,
        homepage=homepage,
        topics=repo_info.topics,
        license_spdx=repo_info.license_spdx or "MIT",
    )


def calculate_sha256(url: str, chunk_size: int = 8192) -> str:
    logger.info("Downloading %s to calculate SHA256...", url)
    sha256 = hashlib.sha256()
    resp = requests.get(url, stream=True, timeout=60)
    resp.raise_for_status()
    for chunk in resp.iter_content(chunk_size=chunk_size):
        if chunk:
            sha256.update(chunk)
    return sha256.hexdigest()
