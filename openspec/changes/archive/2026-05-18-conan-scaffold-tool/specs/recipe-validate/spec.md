# recipe-validate Specification

## Purpose

Validate a generated CCI recipe directory against expected structure, metadata integrity, and syntactic correctness.

## Requirements

### Requirement: Directory Structure Validation

The system MUST verify the recipe directory contains: `conanfile.py`, `conandata.yml`, `config.yml`, `test_package/CMakeLists.txt`, `test_package/conanfile.py`, and at least one `test_package/test_*.cpp`. Missing files MUST be reported with their paths.

#### Scenario: Complete recipe passes

- GIVEN a recipe directory with all required files
- WHEN `conan-scaffold validate <dir>` runs
- THEN exit code is 0 and no structural errors are printed

#### Scenario: Missing test_package

- GIVEN a recipe directory missing `test_package/`
- WHEN `conan-scaffold validate <dir>` runs
- THEN the system prints "MISSING: test_package/" and exits with code 1

### Requirement: conanfile.py Field Validation

The system MUST check `conanfile.py` defines: `name`, `version`, `homepage`, `license`, `description`, `package_type`, `exports_sources`, `requirements` (or `no_remote`), and at least one `generate`/`layout`/`package`/`package_info` method. Missing fields MUST be reported.

#### Scenario: Valid conanfile.py

- GIVEN a generated conanfile.py with all mandatory fields
- WHEN `validate` inspects it
- THEN no field errors are printed

#### Scenario: Missing license field

- GIVEN a conanfile.py without `license = "..."` 
- WHEN `validate` inspects it
- THEN it prints "MISSING FIELD: license" and exits with code 1

### Requirement: conandata.yml Integrity

The system MUST verify `conandata.yml` contains a `sources` dictionary keyed by version, each with `url` and `sha256`. The SHA256 MUST match the downloaded tarball if `--check-sha` is set.

#### Scenario: Valid conandata.yml

- GIVEN conandata.yml with `sources: {"1.2.3": {url: "...", sha256: "abc..."}}`
- WHEN `validate` inspects it
- THEN no integrity errors are printed

#### Scenario: SHA256 mismatch

- GIVEN `--check-sha` and the recorded SHA256 does not match the tarball
- WHEN `validate` inspects it
- THEN it prints "SHA256 MISMATCH for version X.Y.Z" and exits with code 1

### Requirement: config.yml Consistency

The system MUST verify `config.yml` is valid YAML and contains at minimum `versions` matching the versions in `conandata.yml`. Version lists MUST be non-empty.

#### Scenario: Version mismatch

- GIVEN config.yml lists `versions: ["1.0.0"]` but conandata.yml has `1.2.3`
- WHEN `validate` inspects
- THEN it prints "VERSION MISMATCH: config.yml vs conandata.yml" and exits with code 1

### Requirement: Error Reporting Format

The system MUST print structured errors: `[{SEVERITY}] {target}: {message}` where severity is `ERROR` (exit 1), `WARN` (exit 0 but annotated), or `INFO` (diagnostic). All errors MUST go to stderr; pass messages to stdout.

#### Scenario: Mixed severity output

- GIVEN a recipe with one ERROR and one WARN
- WHEN `validate` runs
- THEN exit code is 1, stderr contains `[ERROR]` lines, stdout contains `[WARN]` lines
