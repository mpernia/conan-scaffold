from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any

import click

from conan_scaffold import __version__
from conan_scaffold.detector import detect_build_system
from conan_scaffold.git_workflow import GitWorkflow, GitWorkflowError
from conan_scaffold.providers.base import (
    AuthError,
    NotFoundError,
    ProviderError,
    ProviderNotFoundError,
    RateLimitError,
    ReleaseInfo,
    RepoInfo,
)
from conan_scaffold.providers.factory import ProviderFactory
from conan_scaffold.scaffold import (
    PackageInfo,
    ScaffoldError,
    scaffold_recipe,
    _to_class_name,
    _lib_name_from,
    _header_name_from,
)
from conan_scaffold.scraper import (
    calculate_sha256,
    calculate_sha256_many,
    filter_versions,
    normalize_version,
    pick_latest,
    sort_versions_semver,
)
from conan_scaffold.validate import CheckResult, validate_recipe


logger = logging.getLogger(__name__)

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_CLI_ERROR = 2
EXIT_NO_VERSIONS = 3
EXIT_CONAN_NOT_FOUND = 4
EXIT_GH_ERROR = 5
EXIT_BUILD_DETECT_FAILED = 6


_OPTION_NAMES: dict[str, str] = {
    "single_version": "version",
    "all_versions": "all",
    "versions_csv": "versions",
}


class MutuallyExclusiveOption(click.Option):
    """Click option class that enforces mutual exclusion with other options."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.mutually_exclusive = kwargs.pop("mutually_exclusive", [])
        super().__init__(*args, **kwargs)

    def _display_name(self, param_name: str) -> str:
        return _OPTION_NAMES.get(param_name, param_name.replace("_", "-"))

    def handle_parse_result(self, ctx: click.Context, opts: dict[str, Any], args: list[str]) -> Any:
        current_value = opts.get(self.name)
        if current_value is None or current_value is False:
            return super().handle_parse_result(ctx, opts, args)
        for other_name in self.mutually_exclusive:
            other_value = opts.get(other_name)
            if other_value is not None and other_value is not False:
                raise click.UsageError(
                    f"`--{self._display_name(self.name)}` is mutually exclusive "
                    f"with `--{self._display_name(other_name)}`"
                )
        return super().handle_parse_result(ctx, opts, args)


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(levelname)s: %(message)s",
        stream=sys.stderr,
    )


def _exit_code_from_results(results: list[CheckResult]) -> int:
    errors = [r for r in results if r.severity == "error"]
    return EXIT_ERROR if errors else EXIT_OK


def _print_validation(results: list[CheckResult]) -> None:
    for result in results:
        prefix = result.path or ""
        label = f"[{result.severity.upper()}]"
        message = f"{prefix}: {result.message}" if prefix else result.message
        line = f"{label} {message}"
        if result.severity == "error":
            click.echo(line, err=True)
        elif result.severity == "warning":
            click.echo(line, err=True)
        else:
            click.echo(line)


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging")
@click.pass_context
def cli(ctx: click.Context, verbose: bool) -> None:
    _setup_logging(verbose)
    ctx.ensure_object(dict)


@cli.command()
@click.argument("url")
@click.option("--dir", "-d", default=".", help="Output directory for the scaffolded recipe", show_default=True)
@click.option(
    "--version", "single_version",
    cls=MutuallyExclusiveOption,
    mutually_exclusive=["all_versions", "since", "versions_csv"],
    help="Single version to scaffold",
)
@click.option(
    "--all", "all_versions",
    is_flag=True,
    cls=MutuallyExclusiveOption,
    mutually_exclusive=["single_version"],
    help="Scaffold all versions",
)
@click.option(
    "--since",
    cls=MutuallyExclusiveOption,
    mutually_exclusive=["single_version"],
    help="Scaffold versions since this semver boundary (inclusive)",
)
@click.option(
    "--versions", "versions_csv",
    cls=MutuallyExclusiveOption,
    mutually_exclusive=["single_version"],
    help="Comma-separated list of specific versions to scaffold",
)
@click.option("--include-prerelease", is_flag=True, help="Include pre-release versions")
@click.option(
    "--build",
    default="auto",
    type=click.Choice(["auto", "cmake", "meson", "autotools", "header-only"], case_sensitive=False),
    help="Build system override",
    show_default=True,
)
@click.option("--host", help="Custom hostname for self-hosted GitLab instances")
@click.option("--name", help="Override the detected recipe name")
def init(
    url: str,
    dir: str,
    single_version: str | None,
    all_versions: bool,
    since: str | None,
    versions_csv: str | None,
    include_prerelease: bool,
    build: str,
    host: str | None,
    name: str | None,
) -> None:
    """Scaffold a complete CCI recipe from a repository URL."""

    try:
        provider = ProviderFactory.from_url(url, host=host)
    except ProviderNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(EXIT_CLI_ERROR)

    click.echo(f"Fetching repository metadata...", err=True)

    try:
        repo_info = provider.get_metadata()
    except AuthError as e:
        click.echo(f"Authentication failed: {e}", err=True)
        sys.exit(EXIT_CLI_ERROR)
    except RateLimitError as e:
        click.echo(f"Rate limit exceeded: {e}", err=True)
        sys.exit(EXIT_CLI_ERROR)
    except ProviderError as e:
        click.echo(f"Error fetching repository: {e}", err=True)
        sys.exit(EXIT_ERROR)

    click.echo(f"Repository: {repo_info.owner}/{repo_info.name}", err=True)
    click.echo(f"Description: {repo_info.description}", err=True)

    click.echo(f"Fetching releases...", err=True)

    try:
        releases = provider.get_versions()
    except ProviderError as e:
        click.echo(f"Error fetching releases: {e}", err=True)
        sys.exit(EXIT_ERROR)

    if not releases:
        click.echo("No versions found for this repository", err=True)
        sys.exit(EXIT_NO_VERSIONS)

    if not include_prerelease:
        releases = [r for r in releases if not r.is_prerelease]

    releases = sort_versions_semver(releases)

    if single_version:
        normalized_target = normalize_version(single_version)
        matched = [r for r in releases if r.version == normalized_target]
        if not matched:
            click.echo(f"Version '{single_version}' not found among releases", err=True)
            sys.exit(EXIT_CLI_ERROR)
        selected_releases = [matched[0]]
    elif all_versions:
        selected_releases = releases
    elif since:
        selected_releases = filter_versions(releases, since=normalize_version(since))
    elif versions_csv:
        versions_list = [v.strip() for v in versions_csv.split(",") if v.strip()]
        selected_releases = filter_versions(releases, versions_list=versions_list)
    else:
        latest = pick_latest(releases)
        if latest is None:
            click.echo("No stable releases found (use --include-prerelease to include pre-releases)", err=True)
            sys.exit(EXIT_NO_VERSIONS)
        selected_releases = [latest]

    if not selected_releases:
        click.echo("No versions found matching the provided criteria", err=True)
        sys.exit(EXIT_NO_VERSIONS)

    recipe_name = name or repo_info.name
    click.echo(f"Targeting {len(selected_releases)} version(s) for {recipe_name}", err=True)

    if build == "auto":
        detected_build = detect_build_system(provider, repo_info)
        if detected_build == "unknown":
            click.echo(
                "Could not detect build system. Use --build to specify one.",
                err=True,
            )
            sys.exit(EXIT_BUILD_DETECT_FAILED)
        build_system = detected_build
    else:
        build_system = build

    click.echo(f"Build system: {build_system}", err=True)

    click.echo(f"Preparing metadata...", err=True)
    class_name = _to_class_name(recipe_name)
    lib_name = _lib_name_from(recipe_name)
    header_name = _header_name_from(recipe_name)

    repo_url = url.rstrip("/")
    if repo_url.endswith(".git"):
        repo_url = repo_url[:-4]
    homepage = repo_info.homepage or repo_url

    click.echo("", err=True)
    click.echo("Recipe metadata:", err=True)
    click.echo(f"  Name:        {recipe_name}", err=True)
    click.echo(f"  Description: {repo_info.description}", err=True)
    click.echo(f"  Homepage:    {homepage}", err=True)
    click.echo(f"  License:     {repo_info.license_spdx or 'Unknown'}", err=True)
    click.echo(f"  Topics:      {', '.join(repo_info.topics) if repo_info.topics else '(none)'}", err=True)
    click.echo(f"  Build:       {build_system}", err=True)
    click.echo(f"  Versions:    {len(selected_releases)}", err=True)

    for rel in selected_releases:
        click.echo(f"    - {rel.version}", err=True)

    click.echo("", err=True)

    edit_meta = click.confirm("Edit metadata before generating?", default=False, err=True)

    final_description = repo_info.description
    final_license = repo_info.license_spdx or "Unknown"
    final_topics = repo_info.topics[:]

    if edit_meta:
        final_description = click.prompt("Description", default=final_description, err=True)
        final_license = click.prompt("License (SPDX)", default=final_license, err=True)
        topics_str = click.prompt("Topics (comma-separated)", default=", ".join(final_topics), err=True)
        final_topics = [t.strip() for t in topics_str.split(",") if t.strip()]

    is_multi = len(selected_releases) > 1
    tarball_urls: list[str] = []
    version_url_map: dict[str, str] = {}

    if is_multi:
        for rel in selected_releases:
            tu = rel.tarball_url or provider.get_tarball_url(rel.version)
            tarball_urls.append(tu)
            version_url_map[rel.version] = tu
    else:
        rel = selected_releases[0]
        tarball_url = rel.tarball_url or provider.get_tarball_url(rel.version)
        tarball_urls.append(tarball_url)

    click.echo(f"Calculating SHA256 checksums...", err=True)
    sha256_results = calculate_sha256_many(tarball_urls)

    if is_multi:
        versions_dict: dict[str, dict[str, str]] = {}
        for rel in selected_releases:
            tu = version_url_map[rel.version]
            sha = sha256_results.get(tu, "")
            versions_dict[rel.version] = {"url": tu, "sha256": sha}
            if not sha:
                click.echo(f"  Warning: SHA256 failed for {rel.version}", err=True)

        info = PackageInfo(
            name=recipe_name,
            version="",
            homepage=homepage,
            license=final_license,
            description=final_description,
            topics=final_topics,
            sha256="",
            url="",
            repo_url=repo_url,
            lib_name=lib_name,
            header_name=header_name,
            build_system=build_system,
            versions=versions_dict,
            class_name=class_name,
        )
    else:
        rel = selected_releases[0]
        sha = sha256_results.get(tarball_urls[0], "")
        info = PackageInfo(
            name=recipe_name,
            version=rel.version,
            homepage=homepage,
            license=final_license,
            description=final_description,
            topics=final_topics,
            sha256=sha,
            url=tarball_urls[0],
            repo_url=repo_url,
            lib_name=lib_name,
            header_name=header_name,
            build_system=build_system,
            versions={},
            class_name=class_name,
        )

    if not click.confirm("Generate recipe?", default=True, err=True):
        click.echo("Aborted.", err=True)
        sys.exit(EXIT_OK)

    try:
        output_path = Path(dir)
        recipe_dir = scaffold_recipe(info, output_dir=output_path)
        click.echo(f"Recipe scaffolded at: {recipe_dir}")
    except ScaffoldError as e:
        click.echo(f"Error generating recipe: {e}", err=True)
        sys.exit(EXIT_ERROR)


@cli.command()
@click.argument("dir", type=click.Path(exists=True, file_okay=False))
def validate(dir: str) -> None:
    """Validate a generated CCI recipe directory."""

    results = validate_recipe(dir)

    _print_validation(results)

    errors = [r for r in results if r.severity == "error"]
    warnings = [r for r in results if r.severity == "warning"]

    if errors:
        click.echo(f"Validation failed: {len(errors)} error(s)", err=True)
        sys.exit(EXIT_ERROR)
    if warnings:
        click.echo(f"Validation passed with {len(warnings)} warning(s)", err=True)
        sys.exit(EXIT_OK)

    click.echo("Validation passed: all checks OK")
    sys.exit(EXIT_OK)


@cli.command()
@click.argument("dir", type=click.Path(exists=True, file_okay=False))
@click.option("--version", "override_version", help="Override the version in conanfile.py before building")
@click.option("--force", is_flag=True, help="Force rebuild even if already cached")
def create(dir: str, override_version: str | None, force: bool) -> None:
    """Build and locally validate a recipe via conan create."""

    import subprocess
    import re

    recipe_dir = Path(dir)
    conanfile = recipe_dir / "conanfile.py"

    if not conanfile.exists():
        click.echo(f"conanfile.py not found in {dir}", err=True)
        sys.exit(EXIT_ERROR)

    version = override_version or ""
    if not version:
        version_match = re.search(r'version\s*=\s*"([^"]+)"', conanfile.read_text())
        if version_match:
            version = version_match.group(1)
        else:
            click.echo("Could not determine version from conanfile.py", err=True)
            sys.exit(EXIT_ERROR)

    if override_version:
        content = conanfile.read_text()
        content = re.sub(
            r'version\s*=\s*"[^"]+"',
            f'version = "{override_version}"',
            content,
        )
        conanfile.write_text(content)
        click.echo(f"Updated conanfile.py version to {override_version}", err=True)

    try:
        result = subprocess.run(
            ["conan", "create", str(recipe_dir), f"--version={version}"],
            check=False,
            timeout=600,
        )

        if result.returncode == 0:
            click.echo(f"Build successful: {recipe_dir.name}/{version}")
            sys.exit(EXIT_OK)
        else:
            click.echo("Build failed", err=True)
            sys.exit(result.returncode)

    except FileNotFoundError:
        click.echo("conan CLI not found: is Conan installed?", err=True)
        sys.exit(EXIT_CONAN_NOT_FOUND)


@cli.command()
@click.argument("dir", type=click.Path(exists=True, file_okay=False))
@click.option("--dry-run", is_flag=True, help="Show planned actions without executing")
@click.option("--pr-template", "pr_template_path", help="Path to a Jinja2 PR template file")
def pr(dir: str, dry_run: bool, pr_template_path: str | None) -> None:
    """Fork conan-center-index, commit the recipe, and create a PR."""

    import subprocess
    import re

    recipe_dir = Path(dir)
    conanfile = recipe_dir / "conanfile.py"

    if not conanfile.exists():
        click.echo(f"conanfile.py not found in {dir}", err=True)
        sys.exit(EXIT_ERROR)

    content = conanfile.read_text()

    name_match = re.search(r'name\s*=\s*"([^"]+)"', content)
    version_match = re.search(r'version\s*=\s*"([^"]+)"', content)

    if not name_match or not version_match:
        click.echo("Could not parse name/version from conanfile.py", err=True)
        sys.exit(EXIT_ERROR)

    recipe_name = name_match.group(1)
    recipe_version = version_match.group(1)

    metadata: dict[str, Any] = {}
    for field, key in [("description", "description"), ("license", "license")]:
        fm = re.search(rf'{field}\s*=\s*"([^"]+)"', content)
        if fm:
            metadata[key] = fm.group(1)

    topics_match = re.search(r'topics\s*=\s*\(([^)]+)\)', content)
    if topics_match:
        raw = topics_match.group(1)
        topics = re.findall(r'"([^"]+)"', raw)
        if topics:
            metadata["topics"] = topics

    try:
        workflow = GitWorkflow(dry_run=dry_run)
        result = workflow.run_pr_workflow(
            recipe_dir=recipe_dir,
            recipe_name=recipe_name,
            version=recipe_version,
            metadata=metadata,
            template_path=pr_template_path,
        )
        click.echo(result)
    except GitWorkflowError as e:
        click.echo(f"PR workflow failed: {e}", err=True)
        sys.exit(EXIT_GH_ERROR)


@cli.command("version")
def version() -> None:
    """Print the installed version of conan-scaffold."""
    click.echo(f"conan-scaffold v{__version__}")


if __name__ == "__main__":
    cli()
