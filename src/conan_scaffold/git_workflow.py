"""Git and GitHub PR workflow via gh CLI."""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, Undefined

logger = logging.getLogger(__name__)

CCI_UPSTREAM = "conan-io/conan-center-index"
CCI_REMOTE = "https://github.com/conan-io/conan-center-index.git"


class GitWorkflowError(Exception):
    """Error during Git workflow operations."""

    def __init__(self, message: str, command: str | None = None, exit_code: int | None = None) -> None:
        self.command = command
        self.exit_code = exit_code
        super().__init__(message)


class GitWorkflow:
    """Manage CCI PR workflow via gh CLI.

    Handles forking, branching, committing, pushing, and PR creation.
    """

    def __init__(self) -> None:
        self._dry_run: bool = False

    def _check_gh_installed(self) -> None:
        if not shutil.which("gh"):
            raise GitWorkflowError("gh CLI not found. Install GitHub CLI (https://cli.github.com)")
        try:
            result = subprocess.run(["gh", "--version"], capture_output=True, text=True, check=False)
            if result.returncode != 0:
                raise GitWorkflowError("gh CLI is not working properly")
        except FileNotFoundError:
            raise GitWorkflowError("gh CLI not found. Install GitHub CLI (https://cli.github.com)")

    def ensure_fork(self) -> None:
        self._check_gh_installed()
        if self._dry_run:
            logger.info("[dry-run] gh repo fork conan-io/conan-center-index --remote=false")
            return
        logger.info("Forking conan-io/conan-center-index...")
        result = subprocess.run(
            ["gh", "repo", "fork", CCI_UPSTREAM, "--remote=false"],
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0 and "already exists" not in result.stderr.lower():
            raise GitWorkflowError(
                f"Failed to fork repository: {result.stderr.strip()}",
                command="gh repo fork",
                exit_code=result.returncode,
            )

    def create_branch(self, branch_name: str) -> None:
        self._check_gh_installed()
        if self._dry_run:
            logger.info("[dry-run] git checkout -b %s", branch_name)
            return
        logger.info("Creating branch %s...", branch_name)
        result = subprocess.run(
            ["git", "checkout", "-b", branch_name],
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0:
            raise GitWorkflowError(
                f"Failed to create branch: {result.stderr.strip()}",
                command=f"git checkout -b {branch_name}",
                exit_code=result.returncode,
            )

    def commit_all(self, recipe_dir: Path, message: str) -> None:
        self._check_gh_installed()
        recipe_dir = recipe_dir.resolve()
        if self._dry_run:
            logger.info("[dry-run] git add %s && git commit -m '%s'", recipe_dir.name, message)
            return
        logger.info("Committing recipe files...")
        result = subprocess.run(
            ["git", "add", str(recipe_dir.name)],
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0:
            raise GitWorkflowError(
                f"Failed to stage files: {result.stderr.strip()}",
                command="git add",
                exit_code=result.returncode,
            )
        result = subprocess.run(
            ["git", "commit", "-m", message],
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0:
            raise GitWorkflowError(
                f"Failed to commit: {result.stderr.strip()}",
                command="git commit",
                exit_code=result.returncode,
            )

    def push(self) -> None:
        self._check_gh_installed()
        if self._dry_run:
            logger.info("[dry-run] git push fork HEAD")
            return
        logger.info("Pushing to fork...")
        result = subprocess.run(
            ["git", "push", "fork", "HEAD"],
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0:
            raise GitWorkflowError(
                f"Failed to push: {result.stderr.strip()}",
                command="git push fork HEAD",
                exit_code=result.returncode,
            )

    def create_pr(self, title: str, body: str) -> str:
        self._check_gh_installed()
        if self._dry_run:
            logger.info("[dry-run] gh pr create --title '%s' --body ...", title)
            return f"https://github.com/{CCI_UPSTREAM}/pull/0"
        logger.info("Creating pull request...")
        result = subprocess.run(
            ["gh", "pr", "create", "--title", title, "--body", body, "--repo", CCI_UPSTREAM],
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0:
            raise GitWorkflowError(
                f"Failed to create PR: {result.stderr.strip()}",
                command="gh pr create",
                exit_code=result.returncode,
            )
        return result.stdout.strip()

    def get_github_user(self) -> str:
        self._check_gh_installed()
        result = subprocess.run(
            ["gh", "api", "user", "--jq", ".login"],
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0:
            raise GitWorkflowError(
                f"Failed to get GitHub user: {result.stderr.strip()}",
                command="gh api user",
                exit_code=result.returncode,
            )
        return result.stdout.strip()

    def build_pr_body(
        self,
        name: str,
        version: str,
        url: str,
        skip_checks: bool = False,
        github_user: str = "",
        template_path: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        template_path = self._find_pr_template(template_path)
        ctx = self._build_template_context(name, version, url, github_user, metadata)

        if template_path:
            try:
                return self._render_pr_template(template_path, {"env": ctx, "name": name, "version": version})
            except GitWorkflowError as e:
                logger.warning("PR template rendering failed, using fallback: %s", e)

        lines = [
            f"## {name}: add version {version}",
            "",
            f"### Source URL",
            "",
            url,
            "",
            "### Description",
            "",
            f"Scaffolded recipe for **{name}** version **{version}**",
            "generated with [conan-scaffold](https://github.com/conan-io/conan-scaffold).",
            "",
        ]
        if skip_checks:
            lines.append("<!-- skip-ci -->")
        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append("**This PR was automatically generated by conan-scaffold.**")

        return "\n".join(lines)

    def run_pr_workflow(
        self,
        recipe_dir: str | Path,
        branch_name: str,
        commit_message: str,
        skip_checks: bool = False,
        template_path: str | None = None,
        template_metadata: dict[str, Any] | None = None,
    ) -> str:
        self.ensure_fork()
        self.create_branch(branch_name)
        self.commit_all(Path(recipe_dir), commit_message)
        self.push()

        name = Path(recipe_dir).resolve().name

        try:
            conandata_path = Path(recipe_dir) / "conandata.yml"
            version_label = name
            if conandata_path.exists():
                data = yaml.safe_load(conandata_path.read_text("utf-8"))
                if isinstance(data, dict) and isinstance(data.get("sources"), dict):
                    all_versions = list(data["sources"].keys())
                    if all_versions:
                        version_label = f"v{all_versions[0]}"
                        if len(all_versions) > 1:
                            version_label += f" and {len(all_versions) - 1} more"
        except Exception:
            version_label = name

        title = f"{name}: add version {version_label}"
        body = self.build_pr_body(
            name=name,
            version=version_label,
            url=f"https://github.com/conan-io/conan-center-index/tree/master/recipes/{name}",
            skip_checks=skip_checks,
            template_path=template_path,
            metadata=template_metadata,
        )

        return self.create_pr(title, body)

    @staticmethod
    def fetch_url(recipe_dir: str | Path) -> str:
        conandata_path = Path(recipe_dir) / "conandata.yml"
        if conandata_path.exists():
            data = yaml.safe_load(conandata_path.read_text("utf-8"))
            if isinstance(data, dict) and isinstance(data.get("sources"), dict):
                for ver, info in data["sources"].items():
                    if isinstance(info, dict) and "url" in info and isinstance(info["url"], str):
                        return info["url"]
        return ""

    @staticmethod
    def _find_pr_template(explicit_path: str | None) -> str | None:
        if explicit_path:
            p = Path(explicit_path).expanduser().resolve()
            if p.is_file():
                logger.debug("Using explicit PR template: %s", p)
                return str(p)

        cwd = Path.cwd() / ".github" / "PULL_REQUEST_TEMPLATE.md"
        if cwd.is_file():
            logger.debug("Using CWD PR template: %s", cwd)
            return str(cwd)

        home = Path.home() / ".config" / "conan-scaffold" / "PULL_REQUEST_TEMPLATE.md"
        if home.is_file():
            logger.debug("Using config PR template: %s", home)
            return str(home)

        return None

    @staticmethod
    def _render_pr_template(template_path: str, context: dict[str, Any]) -> str:
        try:
            content = Path(template_path).read_text("utf-8")
            env = Environment(undefined=Undefined)
            tpl = env.from_string(content)
            return tpl.render(**context)
        except Exception as e:
            raise GitWorkflowError(f"Failed to render PR template: {e}")

    @staticmethod
    def _build_template_context(
        name: str,
        version: str,
        url: str,
        github_user: str,
        metadata: dict[str, Any] | None,
    ) -> dict[str, Any]:
        ctx: dict[str, Any] = {
            "name": name,
            "version": version,
            "url": url,
            "github_user": github_user,
        }
        if metadata:
            ctx.update(metadata)
        return ctx
