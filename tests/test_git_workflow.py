from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from conan_scaffold.git_workflow import GitWorkflow, GitWorkflowError


@pytest.fixture
def workflow() -> GitWorkflow:
    return GitWorkflow()


class TestCheckPrerequisites:

    def test_check_prerequisites_gh_installed(self, workflow):
        with patch("shutil.which", return_value="/usr/bin/gh"):
            with patch("subprocess.run") as mock_run:
                mock_run.return_value = MagicMock(returncode=0)
                workflow._check_gh_installed()

    def test_check_prerequisites_gh_not_installed(self, workflow):
        with patch("shutil.which", return_value=None):
            with pytest.raises(GitWorkflowError, match="gh CLI not found"):
                workflow._check_gh_installed()

    def test_check_prerequisites_gh_broken(self, workflow):
        with patch("shutil.which", return_value="/usr/bin/gh"):
            with patch("subprocess.run") as mock_run:
                mock_run.return_value = MagicMock(returncode=1)
                with pytest.raises(GitWorkflowError, match="gh CLI is not working"):
                    workflow._check_gh_installed()


class TestBuildPrBody:

    def test_build_pr_body_default(self, workflow):
        body = workflow.build_pr_body(
            name="nlohmann_json",
            version="v3.11.3",
            url="https://github.com/conan-io/conan-center-index/tree/master/recipes/nlohmann_json",
        )
        assert "nlohmann_json: add version v3.11.3" in body
        assert "conan-scaffold" in body
        assert "### Source URL" in body

    def test_build_pr_body_with_skip_checks(self, workflow):
        body = workflow.build_pr_body(
            name="libfoo",
            version="v1.0.0",
            url="https://github.com/conan-io/conan-center-index/tree/master/recipes/libfoo",
            skip_checks=True,
        )
        assert "<!-- skip-ci -->" in body


class TestFindPrTemplate:

    def test_find_pr_template_explicit(self):
        with tempfile.NamedTemporaryFile(suffix=".md", delete=False, mode="w") as f:
            f.write("test template")
            template_path = f.name

        try:
            result = GitWorkflow._find_pr_template(template_path)
            assert result is not None
            assert result == str(Path(template_path).resolve())
        finally:
            Path(template_path).unlink()

    def test_find_pr_template_explicit_not_found(self):
        result = GitWorkflow._find_pr_template("/nonexistent/template.md")
        assert result is None

    def test_find_pr_template_fallback(self):
        with patch("conan_scaffold.git_workflow.Path.is_file", return_value=False):
            result = GitWorkflow._find_pr_template(None)
            assert result is None


class TestRenderPrTemplate:

    def test_render_pr_template(self):
        with tempfile.NamedTemporaryFile(suffix=".md", delete=False, mode="w") as f:
            f.write("Hello {{ name }}!")
            template_path = f.name

        try:
            result = GitWorkflow._render_pr_template(template_path, {"name": "World"})
            assert result == "Hello World!"
        finally:
            Path(template_path).unlink()

    def test_render_pr_template_fallback_on_error(self):
        with tempfile.NamedTemporaryFile(suffix=".md", delete=False, mode="w") as f:
            f.write("{% invalid template %}")
            template_path = f.name

        try:
            with pytest.raises(GitWorkflowError, match="Failed to render PR template"):
                GitWorkflow._render_pr_template(template_path, {})
        finally:
            Path(template_path).unlink()


class TestRunPrWorkflow:

    def test_run_pr_workflow_with_dry_run(self):
        workflow = GitWorkflow()
        workflow._dry_run = True
        with patch.multiple(
            workflow,
            _check_gh_installed=MagicMock(),
            ensure_fork=MagicMock(),
            create_branch=MagicMock(),
            commit_all=MagicMock(),
            push=MagicMock(),
            create_pr=MagicMock(return_value="https://github.com/conan-io/conan-center-index/pull/0"),
        ):
            with tempfile.TemporaryDirectory() as tmpdir:
                conanfile = Path(tmpdir) / "conanfile.py"
                conanfile.write_text('name = "test_pkg"\nversion = "1.0.0"\n')
                result = workflow.run_pr_workflow(
                    recipe_dir=tmpdir,
                    branch_name="test-branch",
                    commit_message="test commit",
                )
                assert "pull/0" in result


class TestEnsureFork:

    def test_ensure_fork_success(self, workflow):
        with patch.object(workflow, "_check_gh_installed"):
            with patch("subprocess.run") as mock_run:
                mock_run.return_value = MagicMock(returncode=0)
                workflow.ensure_fork()

    def test_ensure_fork_already_exists(self, workflow):
        with patch.object(workflow, "_check_gh_installed"):
            with patch("subprocess.run") as mock_run:
                mock_run.return_value = MagicMock(returncode=1, stderr="already exists")
                workflow.ensure_fork()

    def test_ensure_fork_fails(self, workflow):
        with patch.object(workflow, "_check_gh_installed"):
            with patch("subprocess.run") as mock_run:
                mock_run.return_value = MagicMock(returncode=1, stderr="some error")
                with pytest.raises(GitWorkflowError, match="Failed to fork"):
                    workflow.ensure_fork()


class TestBuildTemplateContext:

    def test_build_template_context(self):
        ctx = GitWorkflow._build_template_context(
            name="libfoo",
            version="v1.0.0",
            url="https://github.com/conan-io/conan-center-index",
            github_user="testuser",
            metadata={"extra": "value"},
        )
        assert ctx["name"] == "libfoo"
        assert ctx["version"] == "v1.0.0"
        assert ctx["github_user"] == "testuser"
        assert ctx["extra"] == "value"

    def test_build_template_context_no_metadata(self):
        ctx = GitWorkflow._build_template_context(
            name="libfoo",
            version="v1.0.0",
            url="https://github.com/conan-io/conan-center-index",
            github_user="",
            metadata=None,
        )
        assert ctx["name"] == "libfoo"
        assert ctx["github_user"] == ""


class TestGetGitHubUser:

    def test_get_github_user_success(self, workflow):
        with patch.object(workflow, "_check_gh_installed"):
            with patch("subprocess.run") as mock_run:
                mock_run.return_value = MagicMock(
                    returncode=0, stdout="testuser\n", stderr=""
                )
                assert workflow.get_github_user() == "testuser"

    def test_get_github_user_failure(self, workflow):
        with patch.object(workflow, "_check_gh_installed"):
            with patch("subprocess.run") as mock_run:
                mock_run.return_value = MagicMock(
                    returncode=1, stdout="", stderr="Not logged in"
                )
                with pytest.raises(GitWorkflowError, match="Failed to get GitHub user"):
                    workflow.get_github_user()


class TestFetchUrl:

    def test_fetch_url_with_conandata(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            conandata = Path(tmpdir) / "conandata.yml"
            conandata.write_text("sources:\n  \"1.0.0\":\n    url: \"https://example.com/src.tar.gz\"\n    sha256: \"abc\"\n")
            url = GitWorkflow.fetch_url(tmpdir)
            assert url == "https://example.com/src.tar.gz"

    def test_fetch_url_no_conandata(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            url = GitWorkflow.fetch_url(tmpdir)
            assert url == ""
