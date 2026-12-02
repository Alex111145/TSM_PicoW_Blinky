# Changelog

All notable changes to this project are documented in this file.
Versions before 0.2.1 were not tracked here.

## [1.0.2] - 2026-12-02

### Fixed
- `firmware/test-results/2026-12-01-ci-pico-board/`: the summary of the on-target run of 1 Dec (12 Unity tests with the negative tests, job 1063164) is now in the repository; `*.log` in `firmware/.gitignore` had kept it out, `test-results/**/*.log` is now allowed.
- CI: the firmware jobs (`build`, `firmware-host-test`, `test-on-target`) also run when `firmware-min/` changes, because the host tests compile its sources.
- Stale documentation: `needs` of `deploy` and `web-image-publish` in `cicd/README.md`, Doxygen path of the `build` artifacts, version in the design specification header, release example and plan in `README.md`, Mosquitto version and password file comment in `broker/`, `compose-test` triggers in `web/web-tests.md`, purpose of `firmware-min/`, board lists in `tools/gitlab_setup.py`, renamed CI job in `poker_planning_retro.md`.

## [1.0.1] - 2026-12-01

### Added
- Negative on-target tests: `TestDnsResolver_EmptyNameFails` (DNS group, uses an FFF fake callback) and `TestMqtt_PayloadBufferTooSmall` (Mqtt group).
- Design specification: sequence diagram of the CI test-selection agent (UC2, section 6.1).

### Changed
- CI: `deploy` (release) waits for `firmware-host-test` and, when the board runner is on, `test-on-target`; `web-image-publish` also waits for `compose-test`.
- Web tests: the Playwright test is named as an integration test (`test_integration_frontend_backend.py`); the test doubles have one name each in code and docs (`stub_llm`, `SpyTools`, `DUMMY_CHART`).
- Web image: `HEALTHCHECK` in `web/Dockerfile` (same check as in `docker-compose.yml`); the CI `build` job also keeps the `.elf` (debug symbols) as artifact.
- `tools/avvia_dashboard.ps1` renamed to `tools/start_dashboard.ps1`, messages in English.

### Fixed
- Stale documentation: on-target test groups (`Led`, `Sensor`, `DNS`, `Mqtt`, `Sht31`) in the design specification and in `cicd/README.md`, artifact lifetime (6 months), `tools/` row of the development view.

## [1.0.0] - 2026-12-01

### Added
- Web application (FastAPI) that receives the SHT3x readings over MQTT, keeps the last 100 values, shows them as a chart and gives a recommendation from the school LLM. The LLM reads the data through an MCP server (tool loop); without the LLM a rule-based recommendation is shown.
- Docker image for the web application and Docker Compose setup with two services (`mosquitto` broker with authentication and `web`), both with healthchecks.
- Web tests: pytest unit tests with test doubles, Cypress unit tests of the dashboard page (stubs and spies), integration test frontend ↔ backend with Playwright; overview in `web/web-tests.md`.
- On-target firmware tests (Unity, CTest, J-Link) on a self-hosted runner, enabled with the CI/CD variable `PICO_RUNNER`.
- More on-target tests on the Pico W: stability of the readings, MQTT payload format and SHT31 CRC and conversions (groups `Led`, `Sensor`, `DNS`, `Mqtt`, `Sht31`).
- On-target tests can also run locally in the devcontainer Docker image with a J-Link Remote Server on the host (`firmware/scripts/run-target-tests-docker.sh` / `.ps1`).
- Output of successful test runs stored in `firmware/test-results/` (CI run on the board of 26 Nov, Docker run of 30 Nov), so it does not expire with the job artifacts.
- `DELIVERABLES.md` in the repository root, with a link to every graded part of the project.
- CI: web image built with Docker-in-Docker and pushed to the GitLab Container Registry (`web:latest` on `main`, `web:vX.Y.Z` on tags), tested as a GitLab service, `compose-test` of the whole system, commit-message check, job templates and `workflow` rules.
- CI: smart test-selection agent (`smart-test-agent`) that chooses the test suites of a push through MCP tools and the school LLM, with path guardrails and a fallback.
- CI: memory of past runs for the test-selection agent (professor's feedback): lessons per folder (suites that often fail, suites skipped before a failure on `main`, flaky suites) through the MCP tool `read_memory`; shared through the Package Registry, uploads serialized by the job `agent-memory-sync` (`resource_group`).
- Design specification (C4 levels 1–3, deployment, 4+1 checklist, LLM use cases), branching strategy (`ci-strategy.md`) and Planning Poker retrospective.

### Changed
- Firmware publishes JSON on `pico/sensor/...`, reconnects WiFi and MQTT and has a hardware watchdog.
- File-based CI jobs compare feature branches with `main` (`compare_to`), so a new branch does not start every job.
- Merge requests use a merge commit with the MR title and the closed issues.
- Build and test artifacts are kept for 6 months instead of 1 week.
- Design specification: technology stack in the deployment view, rules of every CI job, test doubles named as stubs, spies and fakes, MVC named as a pattern.
- README completed: configuration, testing guide, CI/CD releases and documentation links.

### Fixed
- Broker configuration: deprecated options and password file permissions.
- MQTT topic of the web application.
- Recurring `test-on-target` timeouts on the runner PC (USB selective suspend).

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
