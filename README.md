# conan-scaffold

Generate **conan-center-index** recipe scaffolds from GitHub URLs — then validate, build, and open pull requests, all from the CLI.

## Prerequisites

- **Python 3.10+**
- **Conan 2.x** — `pipx install conan`
- **gh CLI** (for PR workflow) — https://cli.github.com
- **pipx** recommended for installation — `pipx install python` (if needed)

## Installation

```bash
# Install from source (recommended for development)
pip install -e .

# Or via pipx for isolated install
pipx install .
```

Verify it works:

```bash
conan-scaffold --help
conan-scaffold version
```

## Usage

### `init` — Scaffold a recipe from a GitHub URL

```bash
# Generate recipe for the latest release
conan-scaffold init https://github.com/nlohmann/json

# Specify a version
conan-scaffold init https://github.com/fmtlib/fmt --version 10.1.1

# Custom output directory and recipe name
conan-scaffold init https://github.com/gabime/spdlog --dir ./recipes --name spdlog
```

This will:
1. Fetch repo metadata (description, license, topics)
2. Detect the latest stable release (or use `--version`)
3. Download the source tarball and compute SHA256
4. Render 6 template files into `{output_dir}/{recipe_name}/`

### `validate` — Check a recipe directory

```bash
# Validate a generated recipe
conan-scaffold validate ./recipes/json

# With SHA256 verification (downloads archives)
conan-scaffold validate ./recipes/json --check-sha
```

Runs 11 checklist checks:
- `[ERROR]` — Missing required files, Python syntax errors
- `[WARN]` — Non-standard SPDX license, version format issues
- `[INFO]` — Missing optional test files and CMakeLists.txt

### `create` — Build a recipe locally

```bash
# Build a recipe
conan-scaffold create ./recipes/json

# Override version and force rebuild
conan-scaffold create ./recipes/json --version 3.11.4 --force
```

### `pr` — Open a CCI pull request

```bash
# Preview what the PR would do (no changes made)
conan-scaffold pr ./recipes/json --dry-run

# Create the PR for real
conan-scaffold pr ./recipes/json

# Custom commit message
conan-scaffold pr ./recipes/json -m "json: add version 3.11.3"
```

The PR workflow:
1. Fork `conan-io/conan-center-index` (if not already forked)
2. Create branch `{name}/version_{version}`
3. Commit recipe files
4. Push to fork
5. Open PR with CCI-standard title and body

### `version` — Print version

```bash
conan-scaffold version
```

## Configuration

### `GITHUB_TOKEN`

Set this environment variable for higher API rate limits:

```bash
export GITHUB_TOKEN="ghp_xxxxxxxxxxxxxxxxxxxx"
```

Without a token, the tool falls back to:
1. `gh api` (if gh CLI is installed and authenticated)
2. Anonymous requests (rate limited to 60/hour)

## Shell Autocomplete

The `click` library provides shell completion via environment variable:

```bash
# Bash
eval "$(_CONAN_SCAFFOLD_COMPLETE=bash_source conan-scaffold)"

# Zsh
eval "$(_CONAN_SCAFFOLD_COMPLETE=zsh_source conan-scaffold)"

# Fish
_CONAN_SCAFFOLD_COMPLETE=fish_source conan-scaffold | source
```

Add the appropriate line to your shell's rc file for persistent setup.

## Development

```bash
# Clone and install in editable mode
git clone <repo>
cd conan-scaffold
pip install -e ".[dev]"

# Run tests
pytest

# Run with verbose logging
conan-scaffold --verbose init https://github.com/nlohmann/json
```

## CCI Contribution Flow

The typical CCI contribution workflow using this tool:

```bash
# 1. Scaffold the recipe
conan-scaffold init https://github.com/nlohmann/json -d ./recipes

# 2. Validate locally
conan-scaffold validate ./recipes/json

# 3. Build and test
conan-scaffold create ./recipes/json

# 4. Open PR
conan-scaffold pr ./recipes/json
```

## Limitations

- Single-version scaffolding only (one version per `init` call)
- CMake-based recipes only (default templates assume CMake)
- No support for Conan 1.x recipes
- SHA256 verification requires downloading the archive
- PR workflow requires `gh` CLI to be installed and authenticated
- Test package uses `explicit` test type (no auto-discovery)
