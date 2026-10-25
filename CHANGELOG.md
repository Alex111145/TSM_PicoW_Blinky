# Changelog

All notable changes to this project are documented in this file.
Versions before 0.2.1 were not tracked here.

## [0.2.1] - 2026-10-25

### Added
- GitLab CI/CD pipeline (`.gitlab-ci.yml`) that builds the firmware in Docker and publishes releases.
- Builds on branches only run when files in `firmware/` change; tags and manual runs always build.
- Automatic release on tags of the form `vX.Y.Z`: the `.uf2` file is uploaded to the package registry and attached to a GitLab release together with this changelog.
- Doxygen documentation is built in the pipeline and published on GitLab Pages for every release tag.
- The firmware `.uf2` and the generated documentation are available as job artifacts for every build.
- Pipeline can be started manually from the GitLab web UI.

### Changed
- Doxygen configuration reduced in size (fewer generated graphs, fewer input folders) and the README is used as the documentation main page.

### Fixed
- Include of `McuWiFi.h` in `shell.c` used the wrong letter case, which broke the build on Linux.
