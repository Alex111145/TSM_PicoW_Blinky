# CI/CD Pipeline

The GitLab pipeline builds the firmware (`.uf2`) and the Doxygen documentation inside a Docker image. On a release tag it also publishes both.

## Files

| Path | Purpose |
|---|---|
| `.gitlab-ci.yml` | Pipeline definition (repository root) |
| `cicd/Dockerfile` | Build image: toolchain, Pico SDK, builds firmware and documentation |
| `CHANGELOG.md` | Used as the description of every GitLab release |

## When does it run?

| Event | `build` | `deploy` | `pages` |
|---|---|---|---|
| Push to a branch that changes files in `firmware/` | yes | no | no |
| Manual start in GitLab (*Run pipeline*) | yes | no | no |
| Tag `vX.Y.Z` (e.g. `v0.2.1`) | yes | yes | yes |

The `changes` rule only looks at the current push. A push without changes in `firmware/` does not start a pipeline; start it manually in that case.

## Jobs

- **build**: builds the image from `cicd/Dockerfile` (build context = repository root), creates a container and copies out `<APP_NAME>.uf2` and the Doxygen HTML (`doxygen-html/`). Both are kept as artifacts for one week.
- **deploy** (tags only): uploads the `.uf2` to the Package Registry and creates a GitLab Release with `CHANGELOG.md` as description and the `.uf2` as download link.
- **pages** (tags only): publishes the Doxygen documentation on GitLab Pages.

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

- Runner with Docker-in-Docker (privileged).
- GitLab Pages enabled.
- Non-empty `CHANGELOG.md` in the repository root.

## Pitfalls

- File names are case-sensitive on Linux (`McuWiFi.h` is not `McuWifi.h`).
- The Pico SDK version in the Dockerfile must match the TinyUSB API used by McuLib.
- Re-using a tag leaves duplicates in the Release and Package Registry; delete them first.
