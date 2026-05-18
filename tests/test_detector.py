from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from conan_scaffold.detector import SENTINEL_PRIORITY, detect_build_system
from conan_scaffold.providers.base import RepoInfo, RepoProvider


class TestDetectBuildSystem:

    def _make_provider(self, file_exists_map: dict[str, bool]) -> RepoProvider:
        provider = MagicMock(spec=RepoProvider)

        def file_exists_side_effect(path: str) -> bool:
            return file_exists_map.get(path, False)

        provider.file_exists.side_effect = file_exists_side_effect
        return provider

    def _make_repo_info(self, **kwargs) -> RepoInfo:
        defaults = dict(
            name="lib",
            owner="user",
            description="",
            homepage=None,
            topics=[],
            license_spdx=None,
            default_branch="main",
            stars=0,
        )
        defaults.update(kwargs)
        return RepoInfo(**defaults)

    def test_detect_cmake(self):
        provider = self._make_provider({"CMakeLists.txt": True})
        repo_info = self._make_repo_info()
        result = detect_build_system(provider, repo_info)
        assert result == "cmake"

    def test_detect_meson(self):
        provider = self._make_provider({"CMakeLists.txt": False, "meson.build": True})
        repo_info = self._make_repo_info()
        result = detect_build_system(provider, repo_info)
        assert result == "meson"

    def test_detect_autotools(self):
        provider = self._make_provider(
            {"CMakeLists.txt": False, "meson.build": False, "configure.ac": True}
        )
        repo_info = self._make_repo_info()
        result = detect_build_system(provider, repo_info)
        assert result == "autotools"

    def test_detect_header_only(self):
        provider = self._make_provider({})
        repo_info = self._make_repo_info(
            description="Header-only JSON library",
            topics=["header-only"],
        )
        result = detect_build_system(provider, repo_info)
        assert result == "header-only"

    def test_detect_header_only_via_topics(self):
        provider = self._make_provider({})
        repo_info = self._make_repo_info(
            description="JSON library",
            topics=["json", "header-only", "c++"],
        )
        result = detect_build_system(provider, repo_info)
        assert result == "header-only"

    def test_detect_unknown(self):
        provider = self._make_provider({})
        repo_info = self._make_repo_info(
            description="A random project",
            topics=[],
        )
        result = detect_build_system(provider, repo_info)
        assert result == "unknown"

    def test_build_system_priority_cmake_over_meson(self):
        provider = self._make_provider({"CMakeLists.txt": True, "meson.build": True})
        repo_info = self._make_repo_info()
        result = detect_build_system(provider, repo_info)
        assert result == "cmake"

    def test_meson_priority_over_autotools(self):
        provider = self._make_provider(
            {"CMakeLists.txt": False, "meson.build": True, "configure.ac": True}
        )
        repo_info = self._make_repo_info()
        result = detect_build_system(provider, repo_info)
        assert result == "meson"

    def test_header_only_keywords_from_description(self):
        provider = self._make_provider({})
        repo_info = self._make_repo_info(
            description="A single-header C++ library",
            topics=[],
        )
        result = detect_build_system(provider, repo_info)
        assert result == "header-only"
