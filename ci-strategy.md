# CI strategy: trunk-based development

> **In short:** we chose trunk-based development. We are three people with one product and two weeks left, so a `develop` branch and release branches would only add merges. Each issue gets a branch that lives a few days and goes into `main` through a reviewed MR with a green pipeline. Releases are tags on `main`.

Adopted on **24 November 2026** (lesson on CI/CD strategies). Valid for the rest of the project.

## Choice

We use **trunk-based development**: one long-lived branch, `main` (the trunk), plus short-lived feature branches that are merged back into `main` through a merge request (MR). There is no `develop` branch and no release branch.

Why not Gitflow:

- The team is small (3 people) and the project is short (submission on 5 December 2026). Gitflow's `develop`, `release/*` and `hotfix/*` branches add merging work and no safety we need.
- We work in fast iterations. With Gitflow, work waits on `develop` until a release branch is cut. With trunk-based development, every finished change is on `main` the same day and is tested by the pipeline of that merge.
- Long branches are the real risk (conflicts, late integration). Short branches merged often keep each merge small, which is the point of CI.
- We have one product and one released version at a time (firmware + web app), so we never maintain several release lines in parallel.

A **release** is a tag `vX.Y.Z` on `main`. The tag pipeline builds the firmware, uploads the `.uf2` to the Package Registry, creates the GitLab Release and publishes the documentation on GitLab Pages (jobs `deploy` and `pages`), and publishes the web image with the tag `vX.Y.Z` in the Container Registry.

## Rules

| Topic | Rule |
|---|---|
| Branches | Created from the latest `main`. Short name tied to one issue, e.g. `ci-registry-dind`, `fix-mqtt-topic`. One topic per branch. |
| Lifetime | A branch lives a few days at most. Bigger work is split into several issues and several MRs. |
| Integration | Merge `main` into the branch (or rebase) at least once a day while it is open, and always before the MR is merged. |
| `main` | Always green: nobody pushes to it directly, only merge commits from MRs. A broken `main` is fixed first, before any new work. |
| Merge | Merge commit, no squash (as in the project settings), after the pipeline of the branch is green. |

## Commits

Every commit follows **Conventional Commits** and names its issue:

```
<type>(<scope>): <short summary in the imperative>

<optional body: what and why>

Refs #46        (or: Closes #46 in the last commit that finishes the issue)
```

- Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`. A `!` after the scope marks a breaking change.
- Scopes used in this repository: `firmware`, `web`, `mcp`, `broker`, `docker`, `ci`, `cicd`, `design`, `docs`, `plan`, `process`.
- Language: English.
- Example: `ci(docker): build and push the web image to the GitLab Container Registry with DinD`, with `Refs #46` in the body.

## Review

- Every change goes through an MR with **one reviewer** (a second team member; GitLab Free has no required approvals, so the rule is by agreement).
- The pipeline of the MR must be green before the merge.
- The reviewer checks the diff, the commit messages and that the issue is referenced. Open points are fixed with new commits on the same branch.

## Board and issues

The GitLab board **Development** has the columns Backlog, Planned, Doing, Done and Verified.

- An issue moves to *Doing* when the branch is created, to *Done* when the MR is merged and to *Verified* when somebody other than the author has checked the result on `main`.
- When a task is finished, a comment in the issue links the commit (or MR) and tags the team members concerned.

## How the pipeline enforces this

| Rule | Where in `.gitlab-ci.yml` |
|---|---|
| One pipeline per push, no duplicate pipelines for the same change | `workflow: rules` creates pipelines for branches, tags and the *Run pipeline* button, not for `merge_request_event`; the MR shows the pipeline of its source branch |
| Conventional Commits on feature branches | job `commit-lint` (stage `lint`) fails on a wrong subject and warns when there is no `#issue`; commits before 24 November 2026 are ignored |
| Only changed parts are built and tested | rules of `build`, `web-*`, `compose-test`: files of the branch compared with `main` |
| Images are tested before they are published | `web-image` pushes `web:<commit>`, `web-service-test` starts it as a service; `latest` is only moved by `web-image-publish` on `main` after the tests, `vX.Y.Z` only on a release tag |
| `main` stays releasable | the same jobs run again on every merge into `main`; a tag only releases what is already on `main` |
