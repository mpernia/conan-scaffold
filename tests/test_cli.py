from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from conan_scaffold.cli import cli
from conan_scaffold.providers.base import (
    AuthError,
    ProviderNotFoundError,
    RateLimitError,
)


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


class TestCliMainGroup:

    def test_cli_version(self, runner):
        result = runner.invoke(cli, ["version"])
        assert result.exit_code == 0
        assert "conan-scaffold v" in result.output

    def test_cli_no_command(self, runner):
        result = runner.invoke(cli, [])
        assert result.exit_code == 0
        assert "Usage:" in result.output

    def test_cli_verbose(self, runner):
        result = runner.invoke(cli, ["--verbose", "version"])
        assert result.exit_code == 0


class TestCliInit:

    def test_cli_init_help(self, runner):
        result = runner.invoke(cli, ["init", "--help"])
        assert result.exit_code == 0
        assert "URL" in result.output
        assert "--dir" in result.output
        assert "--version" in result.output
        assert "--all" in result.output
        assert "--since" in result.output
        assert "--versions" in result.output
        assert "--build" in result.output
        assert "--host" in result.output

    def test_cli_init_invalid_url(self, runner):
        result = runner.invoke(cli, ["init", "not-a-valid-url"])
        assert result.exit_code != 0

    def test_cli_init_version_all_mutual_exclusion(self, runner):
        result = runner.invoke(
            cli,
            [
                "init",
                "https://github.com/nlohmann/json",
                "--version", "3.11.3",
                "--all",
            ],
        )
        assert result.exit_code != 0
        assert "mutually exclusive" in result.output

    def test_cli_init_version_since_mutual_exclusion(self, runner):
        result = runner.invoke(
            cli,
            [
                "init",
                "https://github.com/nlohmann/json",
                "--version", "3.11.3",
                "--since", "3.0.0",
            ],
        )
        assert result.exit_code != 0
        assert "mutually exclusive" in result.output


class TestCliValidate:

    def test_cli_validate_help(self, runner):
        result = runner.invoke(cli, ["validate", "--help"])
        assert result.exit_code == 0
        assert "DIR" in result.output


class TestCliCreate:

    def test_cli_create_help(self, runner):
        result = runner.invoke(cli, ["create", "--help"])
        assert result.exit_code == 0
        assert "DIR" in result.output
        assert "--version" in result.output
        assert "--force" in result.output


class TestCliPr:

    def test_cli_pr_help(self, runner):
        result = runner.invoke(cli, ["pr", "--help"])
        assert result.exit_code == 0
        assert "DIR" in result.output
        assert "--dry-run" in result.output
        assert "--pr-template" in result.output

    def test_cli_pr_with_invalid_dir(self, runner):
        result = runner.invoke(cli, ["pr", "/nonexistent/path"])
        assert result.exit_code != 0

    def test_cli_pr_dry_run(self, runner, tmp_path):
        conanfile = tmp_path / "conanfile.py"
        conanfile.write_text(
            'name = "test_pkg"\n'
            'version = "1.0.0"\n'
            'description = "test"\n'
            'license = "MIT"\n'
        )
        with patch("conan_scaffold.cli.GitWorkflow") as mock_workflow_class:
            mock_workflow = MagicMock()
            mock_workflow.run_pr_workflow.return_value = "https://github.com/conan-io/conan-center-index/pull/1"
            mock_workflow_class.return_value = mock_workflow
            result = runner.invoke(
                cli,
                ["pr", str(tmp_path), "--dry-run"],
            )
            assert result.exit_code == 0


class TestCliInitErrors:

    def test_cli_init_repo_not_found(self, runner):
        with patch("conan_scaffold.cli.ProviderFactory.from_url") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.get_metadata.side_effect = ProviderNotFoundError("Not found")
            mock_factory.return_value = mock_provider
            result = runner.invoke(cli, ["init", "https://github.com/nonexistent/repo"])
            result.exit_code != 0

    def test_cli_init_rate_limit(self, runner):
        with patch("conan_scaffold.cli.ProviderFactory.from_url") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.get_metadata.side_effect = RateLimitError("Rate limited")
            mock_factory.return_value = mock_provider
            result = runner.invoke(cli, ["init", "https://github.com/nlohmann/json"])
            assert result.exit_code != 0

    def test_cli_init_auth_error(self, runner):
        with patch("conan_scaffold.cli.ProviderFactory.from_url") as mock_factory:
            mock_provider = MagicMock()
            mock_provider.get_metadata.side_effect = AuthError("Auth failed")
            mock_factory.return_value = mock_provider
            result = runner.invoke(cli, ["init", "https://github.com/private/repo"])
            assert result.exit_code != 0
