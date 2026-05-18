from __future__ import annotations

from pathlib import Path

import pytest

from conan_scaffold.validate import CheckResult, Validator, validate_recipe


@pytest.fixture
def validator() -> Validator:
    return Validator()


class TestValidateValidRecipe:

    def test_validate_valid_recipe(self, validator, valid_recipe_dir):
        results = validator.run(valid_recipe_dir)
        errors = [r for r in results if r.severity == "error"]
        assert len(errors) == 0, f"Expected no errors, got: {errors}"

    def test_validate_valid_structure(self, validator, valid_recipe_dir):
        results = validator.run(valid_recipe_dir)
        structure_results = [r for r in results if r.name == "structure"]
        any_error = any(r.severity == "error" for r in structure_results)
        assert not any_error

    def test_validate_valid_conanfile_fields(self, validator, valid_recipe_dir):
        results = validator.run(valid_recipe_dir)
        field_results = [r for r in results if r.name == "conanfile_field"]
        any_error = any(r.severity == "error" for r in field_results)
        assert not any_error

    def test_validate_valid_conanfile_methods(self, validator, valid_recipe_dir):
        results = validator.run(valid_recipe_dir)
        method_results = [r for r in results if r.name == "conanfile_method"]
        any_error = any(r.severity == "error" for r in method_results)
        assert not any_error


class TestValidateInvalidRecipe:

    def test_validate_missing_fields(self, validator, invalid_recipe_dir):
        results = validator.run(invalid_recipe_dir)
        field_results = [r for r in results if r.name == "conanfile_field"]
        errors = [r for r in field_results if r.severity == "error"]
        assert len(errors) > 0

    def test_validate_missing_test_package(self, tmp_path):
        (tmp_path / "conanfile.py").write_text("from conan import ConanFile\nclass Test(ConanFile): pass\n")
        (tmp_path / "conandata.yml").write_text("sources:\n  \"1.0.0\":\n    url: \"https://example.com/src.tar.gz\"\n    sha256: \"abc\"\n")
        (tmp_path / "config.yml").write_text("versions:\n  \"1.0.0\":\n    folder: all\n")
        results = validate_recipe(tmp_path)
        test_pkg_errors = [r for r in results if r.name == "test_package" and r.severity == "error"]
        assert len(test_pkg_errors) > 0

    def test_validate_missing_conandata(self, tmp_path):
        result = Validator()._check_structure(tmp_path)
        conandata_errors = [r for r in result if "conandata.yml" in (r.path or "")]
        assert len(conandata_errors) > 0


class TestValidateConanfileChecks:

    def test_validate_conanfile_not_parseable(self, tmp_path):
        conanfile = tmp_path / "conanfile.py"
        conanfile.write_text("this is not valid python @@@")
        validator = Validator()
        results = validator.run(tmp_path)
        parse_errors = [r for r in results if r.name == "conanfile_parseable" and r.severity == "error"]
        assert len(parse_errors) > 0

    def test_validate_conanfile_fields_missing_homepage(self, tmp_path):
        conanfile = tmp_path / "conanfile.py"
        conanfile.write_text(
            "from conan import ConanFile\n"
            'class TestPkg(ConanFile):\n'
            '    name = "test"\n'
        )
        validator = Validator()
        results = validator.run(tmp_path)
        field_errors = [r for r in results if r.name == "conanfile_field" and r.severity == "error"]
        assert any("homepage" in r.message for r in field_errors)

    def test_validate_conanfile_methods_missing(self, tmp_path):
        conanfile = tmp_path / "conanfile.py"
        conanfile.write_text(
            "from conan import ConanFile\n"
            'class TestPkg(ConanFile):\n'
            '    name = "test"\n'
            '    url = "https://example.com"\n'
            '    description = "test"\n'
            '    license = "MIT"\n'
            '    homepage = "https://example.com"\n'
            '    package_type = "library"\n'
        )
        validator = Validator()
        results = validator.run(tmp_path)
        method_errors = [r for r in results if r.name == "conanfile_method" and r.severity == "error"]
        assert len(method_errors) > 0


class TestValidateConandata:

    def test_validate_conandata_missing_url(self, tmp_path):
        conanfile = tmp_path / "conanfile.py"
        conanfile.write_text(
            "from conan import ConanFile\n"
            'class T(ConanFile):\n'
            '    name = "t"\n'
            '    url = "x"\n'
            '    description = "x"\n'
            '    license = "MIT"\n'
            '    homepage = "x"\n'
            '    package_type = "library"\n'
            '    def source(self): pass\n'
            '    def build(self): pass\n'
            '    def package(self): pass\n'
            '    def package_info(self): pass\n'
        )
        conandata = tmp_path / "conandata.yml"
        conandata.write_text("sources:\n  \"1.0.0\":\n    sha256: \"abc\"\n")
        config = tmp_path / "config.yml"
        config.write_text("versions:\n  \"1.0.0\":\n    folder: all\n")
        validator = Validator()
        results = validator.run(tmp_path)
        url_errors = [r for r in results if r.name == "conandata_url" and r.severity == "error"]
        assert len(url_errors) > 0

    def test_validate_conandata_invalid_yaml(self, tmp_path):
        conanfile = tmp_path / "conanfile.py"
        conanfile.write_text(
            "from conan import ConanFile\n"
            'class T(ConanFile):\n'
            '    name = "t"\n'
            '    url = "x"\n'
            '    description = "x"\n'
            '    license = "MIT"\n'
            '    homepage = "x"\n'
            '    package_type = "library"\n'
            '    def source(self): pass\n'
            '    def build(self): pass\n'
            '    def package(self): pass\n'
            '    def package_info(self): pass\n'
        )
        conandata = tmp_path / "conandata.yml"
        conandata.write_text("invalid: yaml: \n  broken: [\n")
        config = tmp_path / "config.yml"
        config.write_text("versions:\n  \"1.0.0\":\n    folder: all\n")
        validator = Validator()
        results = validator.run(tmp_path)
        parseable = [r for r in results if r.name == "conandata_parseable"]
        assert len(parseable) > 0


class TestValidateConfig:

    def test_validate_version_mismatch(self, tmp_path):
        conanfile = tmp_path / "conanfile.py"
        conanfile.write_text(
            "from conan import ConanFile\n"
            'class T(ConanFile):\n'
            '    name = "t"\n'
            '    url = "x"\n'
            '    description = "x"\n'
            '    license = "MIT"\n'
            '    homepage = "x"\n'
            '    package_type = "library"\n'
            '    def source(self): pass\n'
            '    def build(self): pass\n'
            '    def package(self): pass\n'
            '    def package_info(self): pass\n'
        )
        (tmp_path / "config.yml").write_text("versions:\n  \"1.0.0\":\n    folder: all\n")
        (tmp_path / "conandata.yml").write_text(
            "sources:\n  \"2.0.0\":\n    url: \"https://example.com/src.tar.gz\"\n    sha256: \"0000\"\n"
        )
        validator = Validator()
        results = validator.run(tmp_path)
        mismatch = [r for r in results if r.name == "version_mismatch" and r.severity == "error"]
        assert len(mismatch) > 0


class TestCheckResultDataclass:

    def test_check_result(self):
        result = CheckResult(
            name="test-check",
            severity="error",
            message="Something failed",
            path="/some/path",
        )
        assert result.name == "test-check"
        assert result.severity == "error"
        assert result.message == "Something failed"
        assert result.path == "/some/path"

    def test_check_result_no_path(self):
        result = CheckResult(name="ok-check", severity="ok", message="All good")
        assert result.path is None
