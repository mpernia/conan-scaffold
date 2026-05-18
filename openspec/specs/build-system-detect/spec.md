# build-system-detect Specification

## Purpose

Auto-detect the upstream build system from repo sentinel files and generate the appropriate Conan helpers in `conanfile.py`. The user MAY override detection with `--build`.

## Requirements

### Requirement: CLI Flag

The system MUST accept `--build` on the `init` command with choices: `auto`, `cmake`, `meson`, `autotools`, `header-only`. Default is `auto`.

#### Scenario: Default auto-detect

- GIVEN the user runs `conan-scaffold init <url>` without `--build`
- WHEN no `--build` flag is provided
- THEN the system defaults to `--build auto`

#### Scenario: Explicit build override

- GIVEN the user runs `conan-scaffold init <url> --build meson`
- WHEN the flag is provided
- THEN the system uses Meson helpers regardless of detected sentinel files

### Requirement: Sentinel Detection Priority

The system MUST check repo sentinel files with this priority: `CMakeLists.txt` → CMake, `meson.build` → Meson, `configure.ac` or `Makefile.am` → Autotools. Detection MUST stop at the first match.

#### Scenario: CMakeLists.txt detected

- GIVEN a repo containing `CMakeLists.txt`
- WHEN `--build auto` runs
- THEN the system selects CMake and prints "Detected build system: cmake"

#### Scenario: Multiple sentinel files

- GIVEN a repo containing both `CMakeLists.txt` and `meson.build`
- WHEN auto-detection runs
- THEN the system selects CMake (highest priority) and does NOT check lower-priority files

#### Scenario: No sentinel files found

- GIVEN a repo with no known sentinel files
- WHEN auto-detection runs
- THEN the system prints "Could not detect build system" and exits with code 6

### Requirement: Conan Helper Mapping

Each detected build system MUST render the correct Conan helpers in `conanfile.py.j2`: CMake → `CMakeToolchain`, `CMake`, `CMakeLayout`; Meson → `MesonToolchain`, `Meson`; Autotools → `AutotoolsToolchain`, `Autotools`.

#### Scenario: CMake conanfile

- GIVEN `--build cmake`
- WHEN rendering `conanfile.py`
- THEN the template includes `from conan.tools.cmake import CMake, CMakeToolchain, CMakeLayout` and uses `cmake.configure()` / `cmake.build()`

#### Scenario: Header-only package

- GIVEN `--build header-only`
- WHEN rendering `conanfile.py`
- THEN `package_type = "header-library"`, `settings` is omitted, and no `build()` method is generated

### Requirement: Unknown Build System Error

The system MUST reject unknown `--build` values at the Click argument parsing level with a clear error.

#### Scenario: Invalid choice

- GIVEN the user passes `--build unknown`
- WHEN Click parses the argument
- THEN the CLI prints "Error: Invalid value for '--build': 'unknown' is not one of 'auto', 'cmake', 'meson', 'autotools', 'header-only'" and exits with code 2
