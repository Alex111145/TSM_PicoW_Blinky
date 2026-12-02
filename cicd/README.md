# CI/CD Pipeline

The GitLab pipeline builds the firmware (`.uf2`) and Doxygen documentation, builds and publishes the web application Docker image to the GitLab Container Registry, tests it as a service, and runs web tests. A smart CI agent also selects affected test suites on every branch push. On a release tag the pipeline publishes the firmware and documentation. A job checks commit messages on feature branches (`ci-strategy.md`).

## Files

| Path | Purpose |
|---|---|
| `.gitlab-ci.yml` | Pipeline definition (repository root) |
| `cicd/Dockerfile` | Build image: toolchain, Pico SDK, builds firmware and documentation |
| `web/Dockerfile` | Builds the web application Docker image |
| `ci-strategy.md` | Branching and commit rules that the pipeline enforces (trunk-based development) |
| `CHANGELOG.md` | Used as the description of every GitLab release |

## Pipeline layout

Stages: `lint` → `build` → `test` → `publish` → `deploy`. Jobs with `needs` start as soon as the jobs they need are done, without waiting for the rest of the previous stage.

```
lint     commit-lint
build    build                web-image
test     test-on-target       firmware-host-test   web-test      web-frontend-test  web-service-test   smart-test-agent   compose-test
publish                                                          web-image-publish                                       agent-memory-sync
deploy   deploy   pages
```

| Job | Stage | `needs` | Runs on |
|---|---|---|---|
| `commit-lint` | lint | none | branches other than `main` |
| `build` | build | none | firmware rules |
| `web-image` | build | none | web rules |
| `test-on-target` | test | none | firmware rules, `PICO_RUNNER` = 1 |
| `firmware-host-test` | test | none | firmware rules |
| `web-test` | test | none | every pipeline |
| `web-frontend-test` | test | none | every pipeline |
| `web-service-test` | test | `web-image` | web rules |
| `smart-test-agent` | test | none | every branch push |
| `compose-test` | test | none | compose rules |
| `agent-memory-sync` | publish | `smart-test-agent` (artifacts) | every branch push, also when the agent job failed; `resource_group: ci-agent-memory` |
| `web-image-publish` | publish | `web-image`, `web-service-test`, `web-test`, `web-frontend-test`, `compose-test` | tag `vX.Y.Z`, `main` (web rules) |
| `deploy` | deploy | `build`, `firmware-host-test`, `test-on-target` (optional, only when the board runner is on) | tag `vX.Y.Z` |
| `pages` | deploy | `build` | tag `vX.Y.Z` |

Which pipelines exist (`workflow: rules`): pipelines of branches, of tags and of the *Run pipeline* button. There is no pipeline for merge requests: a push to a branch with an open merge request makes one pipeline, not two, and the merge request shows the pipeline of its source branch.

## When does it run?

| Event | `commit-lint` | `build` | `web-image` | `test-on-target` | `web-test`, `web-frontend-test` | `web-service-test` | `smart-test-agent` | `compose-test` | `web-image-publish` | `deploy` | `pages` |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Push to `main` that changes files in `firmware/` | no | yes | no | yes* | yes | no | yes (all suites) | no | no | no | no |
| Push to `main` that changes files in `web/` | no | no | yes | no | yes | yes | yes (all suites) | yes | yes (`latest`) | no | no |
| Push to another branch whose `firmware/` differs from `main` | yes | yes | no | yes* | yes | no | yes (affected suites) | no | no | no | no |
| Push to another branch whose `web/` differs from `main` | yes | no | yes | no | yes | yes | yes (web suite) | yes | no | no | no |
| Push to a branch with only recognized documentation changes | yes | no | no | no | yes | no | yes (no tests) | no | no | no | no |
| Manual start in GitLab (*Run pipeline*) on `main` | no | yes | yes | yes* | yes | yes | no | yes | yes (`latest`) | no | no |
| Manual start on another branch | yes | yes | yes | yes* | yes | yes | no | yes | no | no | no |
| Tag `vX.Y.Z` (e.g. `v0.2.1`) | no | yes | yes | yes* | yes | yes | no | yes | yes (`vX.Y.Z`) | yes | yes |

\* only when the CI/CD variable `PICO_RUNNER` is `1` (the laptop with the board is online, see below).

`compose-test` also runs when `broker/docker/**/*` or `docker-compose.yml` change. The file-based jobs compare changes with the current push on `main` and with `main` on feature branches (`compare_to: refs/heads/main`). A docs-only feature branch starts `commit-lint` and `smart-test-agent`; the agent can report that no suite is required.

The jobs that depend on files only look at the current push on `main`. On any other branch they compare the branch with `main` (`compare_to: refs/heads/main`), so a new branch that only changes docs starts neither the firmware jobs nor the web image and compose jobs (before, the first push of every new branch counted as "changed"); only `commit-lint` and the web tests run. The web tests (`web-test`, `web-frontend-test`) have no rules: they run on every commit, as the course asks (see `web/web-tests.md`); they need no Docker-in-Docker and take about a minute each.

`smart-test-agent` starts on every branch push, independently of the build jobs. On `main` it runs all registered suites. On feature branches it enforces the suites required by changed paths; recognized documentation-only changes can run no suites, while unknown paths run all suites. It uses the school LLM when `LLM_API_KEY` is configured as a masked, unprotected CI/CD variable. If the LLM is unavailable, the agent first uses the already computed changed-file list to select the required suites; only if obtaining the diff fails or the scope is unknown does it run all suites. Its suites are web pytest, firmware host CTest, and agent self-tests. Hardware tests remain on the opt-in `pico-board` runner.

A change of `.gitlab-ci.yml` counts as a change of every part (and `cicd/Dockerfile` as a change of the firmware), so a merge request that edits the pipeline runs all the jobs it touches.

The web image jobs, `web-test`, and `compose-test` do not need the Pico runner. Web tests intentionally run twice on web changes: once through `smart-test-agent` and once in `web-test`. This is an accepted trade-off that keeps a deterministic gate before `web-image-publish`, independent of LLM selection.

## Jobs

- **commit-lint**: checks the commits of the branch that are not on `main` (merge commits and commits before 24 November 2026 are ignored). The subject must be `<type>(<scope>): <summary>` (types: `feat fix docs style refactor perf test build ci chore revert`), otherwise the job fails. A commit without an issue number (`#46`) only prints a warning. See `ci-strategy.md`.
- **build**: builds the image from `cicd/Dockerfile` (build context = repository root), creates a container and copies out `<APP_NAME>.uf2`, `<APP_NAME>.elf` (with debug symbols) and the Doxygen HTML (`doxygen-html/`). All are kept as artifacts for 6 months (for the grading of the project).
- **web-image**: builds the web application image from `web/Dockerfile` with the `web/` directory as the Docker build context, logs in to the GitLab Container Registry and pushes it as `$CI_REGISTRY_IMAGE/web:<short commit SHA>`. The image `web:latest` is pulled first and used as layer cache (`--cache-from`), so unchanged layers are not built again. The full image name goes to the next jobs as the variable `WEB_IMAGE_TAG` (dotenv artifact).
- **web-service-test**: starts the image that `web-image` has just pushed as a GitLab *service* (alias `web`; the runner pulls it from the Container Registry of the project) and waits up to 60 s for `http://web:8080/api/history`, then checks that the answer is the JSON of the app. This is the way to "create services from the image" with the runner. The school runners pull service images with their own `/root/.docker/config.json`, which has no access to this project; the job therefore sets `DOCKER_AUTH_CONFIG` (it has priority over that file) to its own registry credentials, the job token. The app needs neither the MQTT broker nor an LLM key to start (it retries the broker in the background), so no other service is started; `compose-test` covers the system with the broker.
- **web-image-publish**: runs after `web-image`, `web-service-test`, `web-test`, `web-frontend-test` and `compose-test` are green. It pulls `web:<short SHA>` and pushes it again as `web:latest` (on `main`) or as `web:vX.Y.Z` (on a release tag). So `latest` only ever points to an image that passed the tests.
- **smart-test-agent**: starts on every branch push and uses MCP tools `changed_files`, `list_suites`, `run_suite`, `read_result`, and `read_memory` to select tests. A path-based guardrail adds required suites omitted by the LLM; unknown paths and pushes to `main` run every suite, while recognized docs-only changes need no tests. Only fixed suite commands can run; each suite has a 5–10 minute timeout, the job has a 30-minute timeout, and the agent has a 12-tool-call limit. Web dependencies and Chromium are installed only if the web suite is selected. The job log reports changed files, selection reasons, and results; full suite logs and JUnit output are retained as artifacts. If the LLM is unavailable, the agent uses the changed-file diff to choose suites; if diff retrieval fails, it runs all suites. `FAKE_LLM=true` enables deterministic offline selection for development. Memory: at the start the agent downloads the shared memory from the Package Registry (generic package `ci-agent-memory/1.0.0/memory.json`, `CI_JOB_TOKEN`, last 200 records; the CI cache `ci-agent-memory` is a local fallback). After the run it writes its record (changed paths, selected suites, results, no logs) to `test-results/ci-agent/record.json`. The separate job **agent-memory-sync** (stage `publish`, `resource_group: ci-agent-memory`) downloads the shared file, adds the record and uploads it; the resource group lets only one such job run at a time in the whole project, so two pipelines cannot overwrite each other's records. It needs only the Python standard library and takes a few seconds; it is `allow_failure` so a registry outage does not block a merge; `read_memory` turns it into lessons for the changed folders (suites that often fail, suites skipped before a failure on `main`, flaky suites). Lessons can only add suites or re-run a flaky suite once; they never remove required suites.
- **compose-test**: starts the whole system with `docker compose up -d --build --wait` (dind), as on a laptop: it writes a throw-away `.env` (user `ci`, the job ID as password, no LLM key), waits until both containers are healthy, checks that `/api/history` answers with `"mqtt":true`, that the broker accepts the user and refuses anonymous clients, then `docker compose down -v`. It runs when `web/**/*`, `broker/docker/**/*` or `docker-compose.yml` change (on branches other than `main`: compared with `main`), on a manual start and on a tag.
- **web-test**: installs the web application and test dependencies, installs headless Chromium, and runs the unit and integration tests in `web/tests/`. The pip cache and the Chromium download are cached (key: `web/requirements-test.txt`). Runs in every pipeline.
- **web-frontend-test**: runs the Cypress unit tests of the dashboard page (`web/frontend-tests/`) in the image `cypress/included`; spec output in the log, JUnit report in the merge request. The npm cache is keyed on `package-lock.json`. Runs in every pipeline.
- **deploy** (tags only): runs only after `build`, `firmware-host-test` and, when the board runner is on, `test-on-target` are green, so a release never ships with red firmware tests. It uploads the `.uf2` to the Package Registry and creates a GitLab Release with `CHANGELOG.md` as description and the `.uf2` as download link.
- **pages** (tags only): publishes the Doxygen documentation on GitLab Pages.
- **test-on-target**: runs the Unity tests (groups `Led`, `Sensor`, `DNS`, `Mqtt`, `Sht31`) on the real Pico W with CTest + JRun, on the self-hosted runner `pico-board`. The CTest logs (`firmware/build/Test/Testing/`) are kept as artifacts and the JUnit report is shown in the merge request.
- **firmware-host-test**: builds the firmware unit tests natively (CMake preset `HostTest`, no Pico SDK, no board) in `ubuntu:24.04` and runs them with CTest; JUnit report in the merge request. It runs with the same rules as `build`, independently of `smart-test-agent`, so the host tests always gate a firmware change.

## Docker images in the Container Registry

Jobs that use Docker (`build`, `web-image`, `web-image-publish`, `compose-test`) run in the image `docker:27` with the service `docker:27-dind` (Docker-in-Docker, the runner must be privileged). `web-image` and `web-image-publish` log in first, as in the assignment:

```
echo "$CI_REGISTRY_PASSWORD" | docker login -u "$CI_REGISTRY_USER" --password-stdin "$CI_REGISTRY"
```

This is `docker login -u $CI_REGISTRY_USER -p $CI_REGISTRY_PASSWORD $CI_REGISTRY` with the password on stdin (`-p` prints a warning and shows the password in the process list). The job ends with `docker logout`.

`CI_REGISTRY`, `CI_REGISTRY_USER` and `CI_REGISTRY_PASSWORD` are predefined variables: GitLab sets them for every job (the password is the job token and is valid only while the job runs). They do not have to be saved in *Settings → CI/CD → Variables*; if they are wanted there anyway, a project variable with the same name (masked) overrides the predefined one.

| Image | Tags | Set by |
|---|---|---|
| `registry.<gitlab host>/<project path>/web` | `<short SHA>` | `web-image`, every pipeline with web jobs |
| | `latest` | `web-image-publish` on `main`, after the tests |
| | `vX.Y.Z` | `web-image-publish` on a release tag |

Where to see them: *Deploy → Container Registry* of the project. Run it anywhere with `docker run -p 8080:8080 <image>`; a private project needs `docker login` first (use a deploy token or a personal access token with `read_registry`). Old `<short SHA>` tags can be removed with a cleanup policy (*Settings → Packages and registries → Container registry cleanup policies*).

## Templates and reuse

The `.gitlab-ci.yml` has hidden jobs (names with a leading dot, never run):

| Template | Content | Used by |
|---|---|---|
| `.docker-dind` | image `docker:27`, service `docker:27-dind`, `docker info` | `build`, `web-image`, `web-image-publish`, `compose-test` (`extends`) |
| `.registry-login` | `docker login` in `before_script`, `docker logout` in `after_script` | `web-image`, `web-image-publish` (`!reference`) |
| `.rules-firmware` | rules of the firmware jobs | `build` (`extends`), `test-on-target` (`!reference`) |
| `.rules-web` | rules of the web jobs | `web-image`, `web-service-test` (`extends`) |
| `.rules-compose` | rules of the compose job | `compose-test` (`extends`) |
| `.rules-release` | tag `vX.Y.Z` | `deploy`, `pages` (`extends`), `web-image-publish` (`!reference`) |

With `extends`, lists (`script`, `before_script`, `rules`) of a job replace those of the template and maps (`variables`) are merged. `!reference [.template, key]` pastes one key of a template into a list of the job: `before_script` of `web-image` has both `docker info` and the login, `rules` of `test-on-target` has `PICO_RUNNER != "1"` and then the firmware rules.

## On-target tests on a self-hosted runner (T17)

The shared runners have no Pico W, so the on-target tests run on the laptop that has the kit, as in the Software Evolution labs.

Setup, once, on the laptop with the kit:

1. Toolchain as for a local build: Pico SDK (`PICO_SDK_PATH`), GNU Arm, CMake, Ninja, SEGGER J-Link software with `JRun` on `PATH`. Check that `cmake --preset Test`, `cmake --build --preset app-test` and `ctest --test-dir build/Test` work by hand in `firmware/`.
2. Pico W + SHT31 (I2C0, GP16 SDA, GP17 SCL) + J-Link connected over USB.
3. In GitLab: *Settings → CI/CD → Runners → New project runner*, tag `pico-board`, do **not** run untagged jobs. Copy the runner token.
4. Install GitLab Runner on the laptop and register it with that token, executor `shell`:
   ```
   gitlab-runner register --url https://gitlab.switch.ch --token <runner token> --executor shell
   gitlab-runner start
   ```
   On Windows use `gitlab-runner.exe` and run `gitlab-runner.exe install` once before `start` (the shell is PowerShell).
5. In GitLab: *Settings → CI/CD → Variables*, add `PICO_RUNNER` = `1`.

When the laptop or the kit is not available, set `PICO_RUNNER` to `0` (or stop the runner): the job is then skipped and the other jobs are not blocked.

`APP_NAME` (top of `.gitlab-ci.yml`) must match the target name in `firmware/CMakeLists.txt`.

## Where to find the results

| Result | Location |
|---|---|
| `.uf2` and docs of any build | *Build → Pipelines* → job `build` → artifacts (`.uf2`, `.elf`; unzip and open `doxygen-html/index.html`) |
| Web image (`<short SHA>`, `latest`, `vX.Y.Z`) | *Deploy → Container Registry* |
| Released `.uf2` | *Deploy → Releases* or *Deploy → Package registry* |
| Documentation of the latest release | *Deploy → Pages* |

## Creating a release

1. Update and commit `CHANGELOG.md`.
2. Merge into `main`, then tag there:
   ```bash
   git tag v0.2.1
   git push origin v0.2.1
   ```
3. The tag must match `vX.Y.Z`, otherwise `deploy`, `pages` and the tag `vX.Y.Z` of the web image do not run.

## Requirements

- Runner with Docker-in-Docker (privileged) for the firmware build and the web image, and a runner that can run the Python web-test image.
- Container Registry enabled in the project (*Settings → General → Visibility*), and a runner that may pull the project image as a service (the docker executor does this with the job token).
- For LLM selection: configure `LLM_API_KEY` as a masked, unprotected CI/CD variable so feature-branch jobs can access it. If the LLM is unavailable, the agent uses its precomputed changed-file list to select suites; if diff retrieval fails or scope is unknown, it runs all suites.
- For `test-on-target` only: the self-hosted runner `pico-board` and `PICO_RUNNER` = `1` (see above).
- GitLab Pages enabled.
- Non-empty `CHANGELOG.md` in the repository root.

## Pitfalls

- File names are case-sensitive on Linux (`McuWiFi.h` is not `McuWifi.h`).
- The Pico SDK version in the Dockerfile must match the TinyUSB API used by McuLib.
- Re-using a tag leaves duplicates in the Release and Package Registry; delete them first.
