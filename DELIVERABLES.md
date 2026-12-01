# Deliverables of Group 3

This file points to every part of the group project that is graded (24 points). All links are relative to the root of this repository (`main` branch) unless they point to a GitLab page.

GitLab project: <https://gitlab.switch.ch/hslu/edu/bachelor-engineering-and-architecture/tsm_softweng/tsm_softweng_aut26/group-3/group-3>

| Part | Points | Where |
|------|-------:|-------|
| GitLab board, issues linked to commits, conventional commits, poker planning | 3.5 | [section 1](#1-gitlab-board-issues-and-commits-35-points) |
| Design specification | 3.5 | [section 2](#2-design-specification-35-points) |
| Dockerized app | 3 | [section 3](#3-dockerized-app-3-points) |
| Web app testing | 4 | [section 4](#4-web-app-testing-4-points) |
| Embedded testing | 4 | [section 5](#5-embedded-testing-4-points) |
| Web CI/CD | 3 | [section 6](#6-web-cicd-3-points) |
| Embedded CI/CD | 3 | [section 7](#7-embedded-cicd-3-points) |

## 1. GitLab board, issues and commits (3.5 points)

- Board with the stages Backlog, Planned, Doing, Done, Verified: [Issue board «Development»](https://gitlab.switch.ch/hslu/edu/bachelor-engineering-and-architecture/tsm_softweng/tsm_softweng_aut26/group-3/group-3/-/boards/2222)
- Iterations as milestones (GitLab Free has no iterations): [milestones](https://gitlab.switch.ch/hslu/edu/bachelor-engineering-and-architecture/tsm_softweng/tsm_softweng_aut26/group-3/group-3/-/milestones) `v0.1-mvp`, `v0.2-web`, `v0.3-design`, `v1.0-submission`
- User stories are issues with the label `user story` and a task list; every issue belongs to a milestone: [user stories](https://gitlab.switch.ch/hslu/edu/bachelor-engineering-and-architecture/tsm_softweng/tsm_softweng_aut26/group-3/group-3/-/issues?label_name%5B%5D=user%20story&state=all)
- Planning poker on two user stories, story points per task in the issue description (GitLab Free has no weight): [#40](https://gitlab.switch.ch/hslu/edu/bachelor-engineering-and-architecture/tsm_softweng/tsm_softweng_aut26/group-3/group-3/-/issues/40) (14 points) and [#41](https://gitlab.switch.ch/hslu/edu/bachelor-engineering-and-architecture/tsm_softweng/tsm_softweng_aut26/group-3/group-3/-/issues/41) (11 points); process, disagreements and usefulness: [`poker_planning_retro.md`](poker_planning_retro.md)
- Conventional Commits with the issue number (`Refs #N`, `Closes #N`), checked by the `commit-lint` job on feature branches: [`ci-strategy.md`](ci-strategy.md#commits)
- Code reviews with merge requests (approval and comments by a second member), for example !37, !38, !39, !40, !49, !50: [merged MRs](https://gitlab.switch.ch/hslu/edu/bachelor-engineering-and-architecture/tsm_softweng/tsm_softweng_aut26/group-3/group-3/-/merge_requests?state=merged)
- CI strategy (trunk-based development, not Gitflow): [`ci-strategy.md`](ci-strategy.md)

## 2. Design specification (3.5 points)

- Design specification on `main` in [`design/`](design/): [`design_specification.md`](design/design_specification.md) and [`design_specification.pdf`](design/design_specification.pdf)
  - architecture styles, architectural patterns and design patterns, each with the reason (section 2)
  - C4 system context (section 3), containers (section 4), two component diagrams (section 5)
  - sequence diagram «Get recommendation» (section 6), deployment and technology stack (section 7)
  - Kruchten 4+1 used as a checklist (section 8), critical assessment (section 9)
- LLM use cases (MCP tool calling and LLM agent): [`design/LLM-use-cases.md`](design/LLM-use-cases.md)
- MCP diagrams of the lesson of 27 Oct with the professor's feedback: [`docs/mcp/`](docs/mcp/)

## 3. Dockerized app (3 points)

- One image per main component: web app (backend + MCP server as stdio subprocess) [`web/Dockerfile`](web/Dockerfile); broker `eclipse-mosquitto:2.0.20` with our configuration [`broker/docker/mosquitto.conf`](broker/docker/mosquitto.conf)
- [`docker-compose.yml`](docker-compose.yml): healthchecks, `depends_on: condition: service_healthy`, named volume `web-data` for the readings, secrets only from `.env` ([`.env.example`](.env.example))
- Start: `cp .env.example .env`, set `MQTT_USER` / `MQTT_PASS`, then `docker compose up --build` ([README](README.md#run-the-web-app-and-broker))
- The compose stack also runs on GitLab: job `compose-test` in [`.gitlab-ci.yml`](.gitlab-ci.yml)

## 4. Web app testing (4 points)

- Test documentation (purpose, type, test double and why, link to the test): [`web/web-tests.md`](web/web-tests.md)
- Three frontend unit tests with Cypress and test doubles (stub, spy), the two required plus the error case (`GET /misure` fails): [`web/frontend-tests/cypress/e2e/dashboard_unit.cy.js`](web/frontend-tests/cypress/e2e/dashboard_unit.cy.js)
- Integration test frontend ↔ backend in a browser (Playwright): [`web/tests/test_integration_frontend_backend.py`](web/tests/test_integration_frontend_backend.py)
- More unit and integration tests (pytest): [`web/tests/`](web/tests/)
- Run on every commit: jobs `web-test` and `web-frontend-test` (no rules) in [`.gitlab-ci.yml`](.gitlab-ci.yml), JUnit reports in the pipeline

## 5. Embedded testing (4 points)

- The provided framework (Unity + CTest + J-Run/RTT, groups `Led` and `DNS`) is extended with our own on-target tests; list of all tests and what they check: [`firmware/src/tests/README.md`](firmware/src/tests/README.md)
- Run the on-target tests locally in the Docker image of [`firmware/.devcontainer/`](firmware/.devcontainer/) (J-Link Remote Server on the host): [`firmware/scripts/run-target-tests-docker.sh`](firmware/scripts/run-target-tests-docker.sh) or [`run-target-tests-docker.ps1`](firmware/scripts/run-target-tests-docker.ps1)
- Host tests of the conversion, CRC and MQTT payload helpers (no board needed): [`firmware/src/tests/host/`](firmware/src/tests/host/)
- Test output and artifacts of successful runs: [`firmware/test-results/`](firmware/test-results/)
- The same on-target tests also run in the pipeline on our self-hosted runner with the board (job `test-on-target`, tag `pico-board`): [`cicd/README.md`](cicd/README.md#on-target-tests-on-a-self-hosted-runner-t17)

## 6. Web CI/CD (3 points)

- Pipeline: [`.gitlab-ci.yml`](.gitlab-ci.yml), explained job by job in [`cicd/README.md`](cicd/README.md)
- Docker-in-Docker: `web-image` builds the web image, logs in with `$CI_REGISTRY_USER` / `$CI_REGISTRY_PASSWORD` and pushes `web:<commit sha>` to the [Container Registry](https://gitlab.switch.ch/hslu/edu/bachelor-engineering-and-architecture/tsm_softweng/tsm_softweng_aut26/group-3/group-3/container_registry)
- `web-service-test` starts the pushed image as a `services:` entry and checks the API; `web-image-publish` tags `latest` (main) and the version (release tags) after the tests
- Cheat sheet Level 1 (workflow, stages, variables, before/after_script, image/services, artifacts, cache, rules), Level 2.1 (`needs`), Level 3.1 (hidden templates with `extends` and `!reference`): [`cicd/README.md`](cicd/README.md#templates-and-reuse)
- [Pipelines](https://gitlab.switch.ch/hslu/edu/bachelor-engineering-and-architecture/tsm_softweng/tsm_softweng_aut26/group-3/group-3/-/pipelines)

## 7. Embedded CI/CD (3 points)

- Build in a Docker image and container on GitLab: job `build` with [`cicd/Dockerfile`](cicd/Dockerfile) (Pico SDK, Arm toolchain, Doxygen)
- Build artifacts delivered as files: `TSM_PicoW_Sensor.uf2` and the Doxygen HTML as job artifacts; on a version tag the job `deploy` uploads the `.uf2` to the [Package Registry](https://gitlab.switch.ch/hslu/edu/bachelor-engineering-and-architecture/tsm_softweng/tsm_softweng_aut26/group-3/group-3/-/packages) and creates a [Release](https://gitlab.switch.ch/hslu/edu/bachelor-engineering-and-architecture/tsm_softweng/tsm_softweng_aut26/group-3/group-3/-/releases) with the [`CHANGELOG.md`](CHANGELOG.md); `pages` publishes the [Doxygen documentation](https://group-3-0c42b5.pages.switch.ch)
- Tests in the pipeline: `firmware-host-test` (Docker image `ubuntu:24.04`) and `test-on-target` (board), see section 5
- Release steps: [`cicd/README.md`](cicd/README.md#creating-a-release)
