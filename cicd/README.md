# CI/CD Pipeline

The GitLab pipeline builds the firmware (`.uf2`) and the Doxygen documentation inside a Docker image, builds the web application Docker image, and runs the web tests when files in `web/` change. On a release tag it also publishes the firmware and documentation.

## Files

| Path | Purpose |
|---|---|
| `.gitlab-ci.yml` | Pipeline definition (repository root) |
| `cicd/Dockerfile` | Build image: toolchain, Pico SDK, builds firmware and documentation |
| `web/Dockerfile` | Builds the web application Docker image |
| `CHANGELOG.md` | Used as the description of every GitLab release |

## When does it run?

| Event | `build` | `web-build` | `test-on-target` | `web-test` | `deploy` | `pages` |
|---|---|---|---|---|---|---|
| Push to `main` that changes files in `firmware/` | yes | no | yes* | no | no | no |
| Push to `main` that changes files in `web/` | no | yes | no | yes | no | no |
| Push to another branch whose `firmware/` differs from `main` | yes | no | yes* | no | no | no |
| Push to another branch whose `web/` differs from `main` | no | yes | no | yes | no | no |
| Manual start in GitLab (*Run pipeline*) | yes | yes | yes* | yes | no | no |
| Tag `vX.Y.Z` (e.g. `v0.2.1`) | yes | yes | yes* | yes | yes | yes |

\* only when the CI/CD variable `PICO_RUNNER` is `1` (the laptop with the board is online, see below).

`web-build` and `web-test` do not need the Pico runner. On `main` their `changes` rules only look at the current push. On any other branch they compare the branch with `main` (`compare_to: refs/heads/main`), so a new branch that only changes docs starts neither the firmware jobs nor the web jobs (before, the first push of every new branch counted as "changed"). A push without changes in `firmware/` or `web/` does not start a pipeline; start it manually in that case.

## Jobs

- **build**: builds the image from `cicd/Dockerfile` (build context = repository root), creates a container and copies out `<APP_NAME>.uf2` and the Doxygen HTML (`doxygen-html/`). Both are kept as artifacts for one week.
- **web-build**: builds the web application image from `web/Dockerfile` with the `web/` directory as the Docker build context. It runs when `web/**/*` changes (on branches other than `main`: compared with `main`), on a manual start and on a tag. The image is built locally in the CI job and is not pushed to the Container Registry.
- **compose-test**: starts the whole system with `docker compose up -d --build --wait` (dind), as on a laptop: it writes a throw-away `.env` (user `ci`, the job ID as password, no LLM key), waits until both containers are healthy, checks that `/api/history` answers with `"mqtt":true`, that the broker accepts the user and refuses anonymous clients, then `docker compose down -v`. It runs when `web/**/*`, `broker/docker/**/*` or `docker-compose.yml` change (on branches other than `main`: compared with `main`), on a manual start and on a tag.
- **web-test**: installs the web application and test dependencies, installs headless Chromium, and runs the unit, integration and end-to-end tests in `web/tests/`. It runs when `web/**/*` changes (on branches other than `main`: compared with `main`), on a manual start and on a tag.
- **deploy** (tags only): uploads the `.uf2` to the Package Registry and creates a GitLab Release with `CHANGELOG.md` as description and the `.uf2` as download link.
- **pages** (tags only): publishes the Doxygen documentation on GitLab Pages.
- **test-on-target**: runs the Unity tests (`Led`, `Sensor`, `DNS`) on the real Pico W with CTest + JRun, on the self-hosted runner `pico-board`. The CTest logs (`firmware/build/Test/Testing/`) are kept as artifacts.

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
| `.uf2` and docs of any build | *Build → Pipelines* → job `build` → artifacts (unzip, open `docs/index.html`) |
| Released `.uf2` | *Deploy → Releases* or *Deploy → Package registry* |
| Documentation of the latest release | *Deploy → Pages* |

## Creating a release

1. Update and commit `CHANGELOG.md`.
2. Merge into `main`, then tag there:
   ```bash
   git tag v0.2.1
   git push origin v0.2.1
   ```
3. The tag must match `vX.Y.Z`, otherwise `deploy` and `pages` do not run.

## Requirements

- Runner with Docker-in-Docker (privileged) for the firmware build, and a runner that can run the Python web-test image.
- For `test-on-target` only: the self-hosted runner `pico-board` and `PICO_RUNNER` = `1` (see above).
- GitLab Pages enabled.
- Non-empty `CHANGELOG.md` in the repository root.

## Pitfalls

- File names are case-sensitive on Linux (`McuWiFi.h` is not `McuWifi.h`).
- The Pico SDK version in the Dockerfile must match the TinyUSB API used by McuLib.
- Re-using a tag leaves duplicates in the Release and Package Registry; delete them first.
