from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, TemplateNotFound


logger = logging.getLogger(__name__)


class ScaffoldError(Exception):
    """Raised when template rendering or file generation fails."""

    def __init__(self, message: str, template: str = "") -> None:
        super().__init__(message)
        self.template = template


@dataclass
class PackageInfo:
    """Complete package information needed for template rendering."""

    name: str
    version: str
    homepage: str = ""
    license: str = ""
    description: str = ""
    topics: list[str] = field(default_factory=list)
    sha256: str = ""
    url: str = ""
    repo_url: str = ""
    lib_name: str = ""
    header_name: str = ""
    build_system: str = "cmake"
    versions: dict[str, dict[str, str]] = field(default_factory=dict)
    class_name: str = ""


def _to_class_name(name: str) -> str:
    """Convert a package name to a PascalCase class name.

    Examples: nlohmann-json → NlohmannJson, fmt → Fmt.
    """
    return "".join(word.capitalize() for word in re.split(r"[-_.\s]", name) if word)


def _lib_name_from(name: str) -> str:
    """Derive the library name from the package name.

    For names with hyphens, uses the last segment.
    Example: nlohmann-json → json.
    """
    parts = name.split("-")
    return parts[-1] if parts else name


def _header_name_from(name: str) -> str:
    """Derive the header include path from the package name.

    Returns the package name with .hpp extension.
    """
    return f"{name}.hpp"


class ScaffoldEngine:
    """Jinja2-based template engine for generating CCI recipe files.

    Loads templates from the package's templates/ directory.
    """

    def __init__(self, templates_dir: str | Path | None = None) -> None:
        if templates_dir is None:
            templates_dir = Path(__file__).parent / "templates"
        self._templates_dir = Path(templates_dir)
        self._env = Environment(
            loader=FileSystemLoader(str(self._templates_dir)),
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self._env.filters["quote"] = lambda s: f'"{s}"'

    def _render(self, template_name: str, info: PackageInfo) -> str:
        template = self._env.get_template(template_name)
        context = self._build_context(info)
        return template.render(**context)

    def _build_context(self, info: PackageInfo) -> dict[str, Any]:
        topics = info.topics if info.topics else []
        class_name = info.class_name or _to_class_name(info.name)
        lib_name = info.lib_name or _lib_name_from(info.name)
        header_name = info.header_name or _header_name_from(info.name)

        context: dict[str, Any] = {
            "name": info.name,
            "version": info.version,
            "homepage": info.homepage,
            "license": info.license,
            "description": info.description,
            "topics": topics,
            "sha256": info.sha256,
            "url": info.url,
            "repo_url": info.repo_url,
            "lib_name": lib_name,
            "header_name": header_name,
            "build_system": info.build_system,
            "class_name": class_name,
        }

        if info.versions:
            context["versions"] = info.versions
            context["version"] = ""

        return context

    def render_conanfile(self, info: PackageInfo) -> str:
        return self._render("conanfile.py.j2", info)

    def render_conandata(self, info: PackageInfo) -> str:
        return self._render("conandata.yml.j2", info)

    def render_config(self, info: PackageInfo) -> str:
        return self._render("config.yml.j2", info)

    def render_test_conanfile(self, info: PackageInfo) -> str:
        return self._render("test_package/conanfile.py.j2", info)

    def render_test_cmake(self, info: PackageInfo) -> str:
        return self._render("test_package/CMakeLists.txt.j2", info)

    def render_test_source(self, info: PackageInfo) -> str:
        return self._render("test_package/test_package.cpp.j2", info)


def scaffold_recipe(info: PackageInfo, output_dir: str | Path) -> Path:
    """Render all templates and write them to the output directory.

    Creates the full CCI recipe structure under {output_dir}/{name}/.

    Returns:
        Path to the created recipe directory.
    """
    engine = ScaffoldEngine()

    try:
        files = {
            "conanfile.py": engine.render_conanfile(info),
            "conandata.yml": engine.render_conandata(info),
            "config.yml": engine.render_config(info),
            "test_package/conanfile.py": engine.render_test_conanfile(info),
            "test_package/CMakeLists.txt": engine.render_test_cmake(info),
            "test_package/test_package.cpp": engine.render_test_source(info),
        }
    except TemplateNotFound as e:
        raise ScaffoldError(f"Template not found: {e.name}", template=e.name)
    except Exception as e:
        raise ScaffoldError(f"Template rendering failed: {e}")

    recipe_dir = Path(output_dir) / info.name
    recipe_dir.mkdir(parents=True, exist_ok=True)
    (recipe_dir / "test_package").mkdir(parents=True, exist_ok=True)

    for relative_path, content in files.items():
        filepath = recipe_dir / relative_path
        filepath.write_text(content)
        logger.debug(f"Written: {filepath}")

    logger.info(f"Recipe scaffolded at {recipe_dir}")
    return recipe_dir
