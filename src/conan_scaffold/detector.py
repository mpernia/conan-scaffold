from __future__ import annotations

import logging

from conan_scaffold.providers.base import RepoInfo, RepoProvider


logger = logging.getLogger(__name__)

SENTINEL_PRIORITY: list[tuple[str, str]] = [
    ("CMakeLists.txt", "cmake"),
    ("meson.build", "meson"),
    ("configure.ac", "autotools"),
    ("Makefile.am", "autotools"),
    ("makefile", "makefile"),
    ("Makefile", "makefile"),
    ("BUILD", "bazel"),
    ("BUILD.bazel", "bazel"),
    ("xmake.lua", "xmake"),
    ("SConscript", "scons"),
]

HEADER_ONLY_KEYWORDS = {
    "header-only",
    "header only",
    "single-header",
    "single header",
    "headeronly",
}


def detect_build_system(provider: RepoProvider, repo_info: RepoInfo) -> str:
    """Detect the build system by checking for sentinel files in priority order.

    Checks sentinel files from highest to lowest priority (cmake > meson > autotools
    > makefile > bazel > xmake > scons). If no sentinel is found, checks repository
    metadata for header-only hints. Returns 'unknown' as a last resort.

    Returns:
        One of: cmake, meson, autotools, makefile, bazel, xmake,
                scons, header-only, unknown.
    """
    for sentinel, build_system in SENTINEL_PRIORITY:
        if provider.file_exists(sentinel):
            logger.info(f"Detected build system: {build_system} (sentinel: {sentinel})")
            return build_system

    topics_lower = {t.lower() for t in repo_info.topics}
    desc_lower = (repo_info.description or "").lower()

    if topics_lower & HEADER_ONLY_KEYWORDS or any(kw in desc_lower for kw in HEADER_ONLY_KEYWORDS):
        logger.info("Detected build system: header-only (metadata hint)")
        return "header-only"

    logger.warning("Could not detect build system from sentinel files")
    return "unknown"
