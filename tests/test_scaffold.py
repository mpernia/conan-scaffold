from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from conan_scaffold.scaffold import (
    PackageInfo,
    ScaffoldEngine,
    ScaffoldError,
    _header_name_from,
    _lib_name_from,
    _to_class_name,
    scaffold_recipe,
)


@pytest.fixture
def engine() -> ScaffoldEngine:
    templates_dir = Path(__file__).parent.parent / "src" / "conan_scaffold" / "templates"
    return ScaffoldEngine(templates_dir=str(templates_dir))


@pytest.fixture
def cmake_info() -> PackageInfo:
    return PackageInfo(
        name="nlohmann_json",
        version="3.11.3",
        homepage="https://json.nlohmann.me",
        license="MIT",
        description="JSON for Modern C++",
        topics=["json", "parser", "c++"],
        sha256="abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
        url="https://github.com/nlohmann/json/archive/refs/tags/v3.11.3.tar.gz",
        repo_url="https://github.com/nlohmann/json",
        build_system="cmake",
    )


@pytest.fixture
def header_only_info() -> PackageInfo:
    return PackageInfo(
        name="nlohmann_json",
        version="3.11.3",
        homepage="https://json.nlohmann.me",
        license="MIT",
        description="JSON for Modern C++",
        topics=["json", "parser", "c++"],
        sha256="abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
        url="https://github.com/nlohmann/json/archive/refs/tags/v3.11.3.tar.gz",
        repo_url="https://github.com/nlohmann/json",
        build_system="header-only",
    )


class TestRenderConanfile:

    def test_render_conanfile_cmake(self, engine, cmake_info):
        result = engine.render_conanfile(cmake_info)
        assert "from conan.tools.cmake import CMake, CMakeLayout, CMakeToolchain" in result
        assert "class NlohmannJsonConan(ConanFile):" in result
        assert 'name = "nlohmann_json"' in result
        assert 'license = "MIT"' in result
        assert "def source(self):" in result
        assert "def build(self):" in result
        assert "cmake = CMake(self)" in result

    def test_render_conanfile_meson(self, engine):
        info = PackageInfo(
            name="glib",
            version="2.80.0",
            homepage="https://gtk.org",
            license="LGPL-2.1-only",
            description="GLib library",
            topics=["glib", "gtk"],
            repo_url="https://gitlab.gnome.org/GNOME/glib",
            build_system="meson",
        )
        result = engine.render_conanfile(info)
        assert "from conan.tools.meson import MesonToolchain, Meson" in result
        assert "class GlibConan(ConanFile):" in result
        assert "meson = Meson(self)" in result

    def test_render_conanfile_header_only(self, engine, header_only_info):
        result = engine.render_conanfile(header_only_info)
        assert 'package_type = "header-library"' in result
        assert "from conan.tools.cmake" not in result
        assert "from conan.tools.meson" not in result

    def test_render_conanfile_no_comments(self, engine, cmake_info):
        result = engine.render_conanfile(cmake_info)
        lines_with_hash = [l for l in result.split("\n") if l.strip().startswith("#")]
        assert len(lines_with_hash) == 0

    def test_render_conanfile_autotools(self, engine):
        info = PackageInfo(
            name="libfoo",
            version="1.0.0",
            homepage="https://example.com",
            license="MIT",
            description="A library",
            topics=["foo"],
            repo_url="https://github.com/user/libfoo",
            build_system="autotools",
        )
        result = engine.render_conanfile(info)
        assert "from conan.tools.autotools import AutotoolsToolchain, Autotools" in result
        assert "autotools = Autotools(self)" in result


class TestRenderConandata:

    def test_render_conandata_single(self, engine, cmake_info):
        result = engine.render_conandata(cmake_info)
        assert "sources:" in result
        assert '"3.11.3":' in result
        assert cmake_info.url in result
        assert cmake_info.sha256 in result

    def test_render_conandata_multi(self, engine):
        info = PackageInfo(
            name="nlohmann_json",
            version="",
            repo_url="https://github.com/nlohmann/json",
            build_system="cmake",
            versions={
                "3.11.3": {"url": "https://example.com/a.tar.gz", "sha256": "aaa"},
                "3.10.5": {"url": "https://example.com/b.tar.gz", "sha256": "bbb"},
            },
        )
        result = engine.render_conandata(info)
        assert '"3.11.3":' in result
        assert '"3.10.5":' in result


class TestRenderConfig:

    def test_render_config_single(self, engine, cmake_info):
        result = engine.render_config(cmake_info)
        assert "versions:" in result
        assert '"3.11.3":' in result
        assert "folder: all" in result

    def test_render_config_multi(self, engine):
        info = PackageInfo(
            name="nlohmann_json",
            version="",
            repo_url="https://github.com/nlohmann/json",
            build_system="cmake",
            versions={
                "3.11.3": {"url": "", "sha256": ""},
                "3.10.5": {"url": "", "sha256": ""},
            },
        )
        result = engine.render_config(info)
        assert '"3.11.3":' in result
        assert '"3.10.5":' in result


class TestScaffoldRecipe:

    def test_scaffold_recipe_creates_files(self, cmake_info):
        with tempfile.TemporaryDirectory() as tmpdir:
            recipe_dir = scaffold_recipe(cmake_info, tmpdir)
            assert recipe_dir.exists()
            assert (recipe_dir / "conanfile.py").exists()
            assert (recipe_dir / "conandata.yml").exists()
            assert (recipe_dir / "config.yml").exists()
            assert (recipe_dir / "test_package" / "conanfile.py").exists()
            assert (recipe_dir / "test_package" / "CMakeLists.txt").exists()
            assert (recipe_dir / "test_package" / "test_package.cpp").exists()

            content = (recipe_dir / "conanfile.py").read_text()
            assert "class NlohmannJsonConan(ConanFile):" in content


class TestHelpers:

    def test_to_class_name_simple(self):
        assert _to_class_name("json") == "Json"

    def test_to_class_name_with_hyphen(self):
        assert _to_class_name("nlohmann-json") == "NlohmannJson"

    def test_to_class_name_with_underscore(self):
        assert _to_class_name("nlohmann_json") == "NlohmannJson"

    def test_to_class_name_with_dots(self):
        assert _to_class_name("my.lib") == "MyLib"

    def test_lib_name_from_hyphenated(self):
        assert _lib_name_from("nlohmann-json") == "json"

    def test_lib_name_from_simple(self):
        assert _lib_name_from("zlib") == "zlib"

    def test_header_name_from(self):
        assert _header_name_from("nlohmann-json") == "nlohmann-json.hpp"

    def test_engine_init_invalid_templates_dir(self):
        engine = ScaffoldEngine(templates_dir="/nonexistent/path")
        with pytest.raises(Exception):
            engine.render_conanfile(PackageInfo(name="test", version="1.0.0"))

    def test_scaffold_recipe_creates_recipe_dir(self, cmake_info):
        with tempfile.TemporaryDirectory() as tmpdir:
            recipe_dir = scaffold_recipe(cmake_info, tmpdir)
            assert recipe_dir.name == "nlohmann_json"
