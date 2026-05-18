from __future__ import annotations

import ast
import logging
from dataclasses import dataclass
from pathlib import Path

import yaml


logger = logging.getLogger(__name__)


@dataclass
class CheckResult:
    """Result of a single validation check."""

    name: str
    severity: str
    message: str
    path: str | None = None


REQUIRED_FILES: list[str] = [
    "conanfile.py",
    "conandata.yml",
    "config.yml",
]

REQUIRED_TEST_FILES: list[str] = [
    "test_package/conanfile.py",
    "test_package/CMakeLists.txt",
]

REQUIRED_CONANFILE_FIELDS: set[str] = {
    "name",
    "homepage",
    "url",
    "description",
    "license",
    "package_type",
}

REQUIRED_CONANFILE_METHODS: set[str] = {
    "source",
    "build",
    "package",
    "package_info",
}

SPDX_LICENSES: set[str] = {
    "MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "LGPL-2.1-or-later",
    "LGPL-3.0-or-later", "GPL-2.0-only", "GPL-2.0-or-later", "GPL-3.0-only",
    "GPL-3.0-or-later", "BSL-1.0", "Zlib", "Unlicense", "CC0-1.0",
    "MIT-0", "MPL-2.0", "Apache-1.1", "ISC", "PostgreSQL",
    "0BSD", "NCSA", "LicenseRef-Public-Domain", "Apache-1.0",
    "LGPL-2.1-only", "LGPL-3.0-only", "AGPL-3.0-only", "AGPL-3.0-or-later",
    "EUPL-1.2", "curl", "bzip2-1.0.6", "FSFAP", "FSFUL", "FSFULLR",
    "FTL", "JSON", "OpenSSL", "Python-2.0", "Zend-2.0",
    "libtiff", "libpng-2.0", "LicenseRef-PublicDomain",
    "HPND", "X11", "Sleepycat",
}


def validate_recipe(recipe_dir: str | Path) -> list[CheckResult]:
    """Run all validation checks against a recipe directory.

    Returns:
        A list of CheckResult objects. Error severity items indicate
        validation failures that should cause a non-zero exit code.
    """
    validator = Validator()
    return validator.run(Path(recipe_dir))


class Validator:
    """Checklist-based validator for CCI recipe structure and content."""

    def run(self, recipe_dir: Path) -> list[CheckResult]:
        results: list[CheckResult] = []

        results.extend(self._check_structure(recipe_dir))

        conanfile = recipe_dir / "conanfile.py"
        if conanfile.exists():
            results.extend(self._check_conanfile_fields(conanfile))
            results.extend(self._check_conanfile_methods(conanfile))

        conandata = recipe_dir / "conandata.yml"
        if conandata.exists():
            results.extend(self._check_conandata(conandata))

        config = recipe_dir / "config.yml"
        if config.exists():
            results.extend(self._check_config(config, conandata))

        return results

    def _check_structure(self, recipe_dir: Path) -> list[CheckResult]:
        results: list[CheckResult] = []

        for relative_path in REQUIRED_FILES:
            filepath = recipe_dir / relative_path
            if not filepath.exists():
                results.append(CheckResult(
                    name="structure",
                    severity="error",
                    message=f"Missing required file",
                    path=str(filepath),
                ))

        for relative_path in REQUIRED_TEST_FILES:
            filepath = recipe_dir / relative_path
            if not filepath.exists():
                results.append(CheckResult(
                    name="structure",
                    severity="error",
                    message=f"Missing required test file",
                    path=str(filepath),
                ))

        test_dir = recipe_dir / "test_package"
        if test_dir.exists():
            cpp_files = list(test_dir.glob("test_*.cpp"))
            if not cpp_files:
                results.append(CheckResult(
                    name="test_source",
                    severity="info",
                    message="No test_*.cpp files found in test_package",
                    path=str(test_dir),
                ))
        else:
            results.append(CheckResult(
                name="test_package",
                severity="error",
                message="Missing test_package directory",
                path=str(recipe_dir),
            ))

        return results

    def _check_conanfile_fields(self, conanfile: Path) -> list[CheckResult]:
        results: list[CheckResult] = []
        content = conanfile.read_text()

        try:
            tree = ast.parse(content)
        except SyntaxError as e:
            results.append(CheckResult(
                name="conanfile_parseable",
                severity="error",
                message=f"Python syntax error: {e}",
                path=str(conanfile),
            ))
            return results

        defined_fields: set[str] = set()
        defined_methods: set[str] = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        defined_fields.add(target.id)
            elif isinstance(node, ast.FunctionDef):
                defined_methods.add(node.name)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                defined_fields.add(node.target.id)

        for field in REQUIRED_CONANFILE_FIELDS:
            if field not in defined_fields:
                results.append(CheckResult(
                    name="conanfile_field",
                    severity="error",
                    message=f"Missing required field: {field}",
                    path=str(conanfile),
                ))

        return results

    def _check_conanfile_methods(self, conanfile: Path) -> list[CheckResult]:
        results: list[CheckResult] = []
        content = conanfile.read_text()

        try:
            tree = ast.parse(content)
        except SyntaxError:
            return results

        defined_methods: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                defined_methods.add(node.name)

        for method in REQUIRED_CONANFILE_METHODS:
            if method not in defined_methods:
                results.append(CheckResult(
                    name="conanfile_method",
                    severity="error",
                    message=f"Missing required method: {method}",
                    path=str(conanfile),
                ))

        return results

    def _check_conandata(self, conandata: Path) -> list[CheckResult]:
        results: list[CheckResult] = []
        content = conandata.read_text()

        try:
            data = yaml.safe_load(content)
        except yaml.YAMLError as e:
            results.append(CheckResult(
                name="conandata_parseable",
                severity="warning",
                message=f"Invalid YAML syntax: {e}",
                path=str(conandata),
            ))
            return results

        if not isinstance(data, dict):
            results.append(CheckResult(
                name="conandata_structure",
                severity="error",
                message="conandata.yml must contain a mapping",
                path=str(conandata),
            ))
            return results

        sources = data.get("sources")
        if not isinstance(sources, dict):
            results.append(CheckResult(
                name="conandata_sources",
                severity="error",
                message="Missing 'sources' key with version mapping",
                path=str(conandata),
            ))
            return results

        for version, source_info in sources.items():
            if not isinstance(source_info, dict):
                results.append(CheckResult(
                    name="conandata_entry",
                    severity="error",
                    message=f"Source entry for '{version}' must be a mapping",
                    path=str(conandata),
                ))
                continue
            if "url" not in source_info:
                results.append(CheckResult(
                    name="conandata_url",
                    severity="error",
                    message=f"Missing 'url' for version '{version}'",
                    path=str(conandata),
                ))
            if "sha256" not in source_info:
                results.append(CheckResult(
                    name="conandata_sha256",
                    severity="warning",
                    message=f"Missing 'sha256' for version '{version}'",
                    path=str(conandata),
                ))

        return results

    def _check_config(self, config: Path, conandata: Path) -> list[CheckResult]:
        results: list[CheckResult] = []
        content = config.read_text()

        try:
            config_data = yaml.safe_load(content)
        except yaml.YAMLError as e:
            results.append(CheckResult(
                name="config_parseable",
                severity="warning",
                message=f"Invalid YAML syntax: {e}",
                path=str(config),
            ))
            return results

        if not isinstance(config_data, dict):
            results.append(CheckResult(
                name="config_structure",
                severity="error",
                message="config.yml must contain a mapping",
                path=str(config),
            ))
            return results

        config_versions = config_data.get("versions")
        if not isinstance(config_versions, dict):
            results.append(CheckResult(
                name="config_versions",
                severity="error",
                message="Missing or invalid 'versions' key in config.yml",
                path=str(config),
            ))
            return results

        try:
            conandata_content = conandata.read_text()
            conandata_data = yaml.safe_load(conandata_content)
        except (yaml.YAMLError, FileNotFoundError):
            return results

        if isinstance(conandata_data, dict):
            conandata_sources = conandata_data.get("sources", {})
            if isinstance(conandata_sources, dict):
                config_keys = set(config_versions.keys())
                conandata_keys = set(conandata_sources.keys())
                if config_keys != conandata_keys:
                    missing_in_config = conandata_keys - config_keys
                    missing_in_conandata = config_keys - conandata_keys
                    if missing_in_config:
                        results.append(CheckResult(
                            name="version_mismatch",
                            severity="error",
                            message=f"Versions in conandata.yml but missing in config.yml: {', '.join(sorted(missing_in_config))}",
                            path=str(config),
                        ))
                    if missing_in_conandata:
                        results.append(CheckResult(
                            name="version_mismatch",
                            severity="error",
                            message=f"Versions in config.yml but missing in conandata.yml: {', '.join(sorted(missing_in_conandata))}",
                            path=str(config),
                        ))

        return results
