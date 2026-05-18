# recipe-create Specification

## Purpose

Build and locally validate a CCI recipe via `conan create`.

## Requirements

### Requirement: Version Determination

The system MUST derive the version from `conanfile.py`'s `version` field. The user MAY override with `--version X.Y.Z` which MUST update `conanfile.py` before building.

#### Scenario: Version from conanfile

- GIVEN a recipe with `version = "1.2.3"` in conanfile.py
- WHEN `conan-scaffold create <dir>` runs
- THEN the system builds version 1.2.3

#### Scenario: Explicit version override

- GIVEN a recipe with `version = "1.2.3"` in conanfile.py
- WHEN the user passes `--version 2.0.0`
- THEN the system updates `conanfile.py` version field to 2.0.0 before building

### Requirement: conan create Execution

The system MUST invoke `conan create <dir> --version=<version>` in a subprocess. It MUST stream stdout/stderr in real-time. If `conan` is not found, it MUST exit with code 4 and print "conan CLI not found".

#### Scenario: Successful build

- GIVEN a valid recipe
- WHEN `conan create` completes with exit code 0
- THEN the system prints "Build successful: {name}/{version}" and exits with code 0

#### Scenario: Build failure

- GIVEN a recipe with a compilation error
- WHEN `conan create` returns non-zero
- THEN the system forwards the build output, prints "Build failed", and exits with the same code

### Requirement: Recipe Cache Detection

The system MUST skip rebuild if the recipe version already exists in the local Conan cache and `--force` is not set. It MUST print "Already cached: {name}/{version}" and exit 0.

#### Scenario: Cached version without force

- GIVEN version 1.2.3 is already in the Conan cache
- WHEN `create <dir>` runs without `--force`
- THEN the system skips build with message "Already cached: name/1.2.3" and exits 0

#### Scenario: Cached version with force

- GIVEN version 1.2.3 is already cached
- WHEN `create <dir> --force` runs
- THEN the system rebuilds and replaces the cached package
