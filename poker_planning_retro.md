# Planning poker: retrospective (Group 3)

Task «Expectations for Project planning», issue #39. Players: Alessio, Person 3, Person 2.
Stories estimated: #40 «Run the whole app with Docker Compose» and #41 «Web tests in the CI pipeline», 6 tasks each.

## Estimation summary

| | |
|---|---|
| What a point means | Relative complexity: amount of work, unknowns and risk of a task compared to the others. Not time: points are never converted to hours or days. |
| Reference task | 1 point = update a README section |
| Series | Fibonacci-like cards: 1, 2, 3, 5, 8, 13, plus ? (no idea). No 0, no 21 or higher. |
| Stories | #40 Docker Compose: **14 points**; #41 web tests in CI: **11 points** |
| Where in GitLab | points per task and total in the descriptions of #40 and #41, method in #39 |

## How we did it

- **Unit:** story points, not hours. A point says how big a task is compared to the others (amount of work, unknowns, risk). Reference: 1 point = update a README section.
- **Cards:** 1, 2, 3, 5, 8, 13, ? (no idea).
- **Asynchronous, no meeting:** Alessio split both stories into tasks and prepared a sheet with a base score per task (based on how difficult each task is and how long similar work in the repo took). Person 3 and Person 2 voted alone, without looking at the base score, and sent their cards privately to Alessio, with comments.
- **Final value:** average of the three cards, rounded to the nearest card (exact tie: the higher card). Cards two or more positions apart (e.g. 2 and 5) are discussed in the group chat and voted again.

| Step | Date |
|---|---|
| Sheet sent | 9 Nov 2026 |
| Cards of Person 2 | 10 Nov 2026 |
| Cards of Person 3 | 12 Nov 2026 |

Time each person needed: Alessio 40 min, Person 3 15 min, Person 2 20 min.

## Results

### #40 Run the whole app with Docker Compose

| # | Task | Owner | Alessio (base) | Person 3 | Person 2 | Average | Final |
|---|---|---|---|---|---|---|---|
| 1 | `web/Dockerfile` (MCP server runs inside as a subprocess) | Person 3 | 2 | 2 | 2 | 2 | **2** |
| 2 | `docker-compose.yml`: services `mosquitto` + `web` | Person 3 | 3 | 3 | 3 | 3 | **3** |
| 3 | Broker in compose: `mosquitto.conf`, password file mounted, owner and mode | Alessio | 3 | 5 | 3 | 3.7 | **3** |
| 4 | Volume `web-data` + `env_file: .env`, update `.env.example` | Person 3 | 2 | 2 | 2 | 2 | **2** |
| 5 | Test with the real board | Alessio | 3 | 5 | 3 | 3.7 | **3** |
| 6 | README: start everything with Docker | Person 3 | 1 | 1 | 1 | 1 | **1** |
| | **Total** | | 14 | 18 | 14 | 15.3 | **14** |

### #41 Web tests in the CI pipeline

| # | Task | Owner | Alessio (base) | Person 3 | Person 2 | Average | Final |
|---|---|---|---|---|---|---|---|
| 1 | CI job `web-test` (unit + integration, pytest) | Person 2 | 2 | 2 | 2 | 2 | **2** |
| 2 | CI job `web-e2e` (Playwright, headless Chromium) | Person 2 | 3 | 3 | 5 | 3.7 | **3** |
| 3 | `rules: changes: web/**` | Person 2 | 1 | 1 | 1 | 1 | **1** |
| 4 | JUnit report as artifact | Person 2 | 1 | 1 | 1 | 1 | **1** |
| 5 | CI job that builds the web Docker image | Person 2 | 2 | 3 | 3 | 2.7 | **3** |
| 6 | Green pipeline, link and result in the issue | Person 2 | 1 | 2 | 1 | 1.3 | **1** |
| | **Total** | | 10 | 12 | 13 | 11.7 | **11** |

## Points of disagreement

All differences were between neighbouring cards, so no task needed a discussion or a second vote; the average settled them.

| Task | Cards (A / L / S) | Reason for the higher card | Final |
|---|---|---|---|
| #40 task 3, broker config in compose | 3 / 5 / 3 | Person 3: Mosquitto 2 is picky about the password file (owner, mode); the bind mount was not readable when she tested the broker locally. | 3 |
| #40 task 5, test with the real board | 3 / 5 / 3 | Person 3: hardware; the IP of the PC in the firmware, Windows firewall for port 1883. | 3 |
| #41 task 2, `web-e2e` job | 3 / 3 / 5 | Person 2: Playwright in CI can be tricky because of dependencies and browser images. | 3 |
| #41 task 5, web image build | 2 / 3 / 3 | Person 2: building the web image with Docker-in-Docker needs proper configuration. | 3 |
| #41 task 6, green pipeline | 1 / 2 / 1 | (no comment) | 1 |

## Adjustments and clarifications

- **Owners:** Person 3 #40 tasks 1, 2, 4, 6; Alessio #40 tasks 3 and 5; Person 2 all six tasks of #41. Task 2 of #41 moved from Person 3 to Person 2, because the e2e test already ran in his MR !21. Person 2 agreed with the split, since he needs the CI jobs of #41 for #42 anyway.
- **Estimated after the work:** much of #41 was already in Person 2's open MR !21 when we voted (e.g. the e2e job of task 2). We estimated these tasks as if they were open.
- **Base score vs. final:** only 1 of 12 tasks changed from the base score: #41 task 5 (2 → 3). The totals stayed the same for #40 (14) and went up by one for #41 (10 → 11).
- **Job names changed later:** the `web-e2e` job of #41 task 2 was merged into `web-test`; the Playwright test now runs there as an integration test (`web/tests/test_integration_frontend_backend.py`).
- **Risk, not size:** the 5s were all about risk (file permissions, hardware, browsers in CI) more than about the amount of work.

## Was the exercise useful?

- **Alessio:** «Useful. Splitting the two stories into small tasks for the sheet was the most valuable part, and Person 3's 5s reminded me that my two tasks (broker in compose, test with the board) carry the most risk.»
- **Person 3:** «Useful for #40, less for #41: most of #41 was already done in MR !21, so we estimated after the work. Next time we should vote before anyone starts.»
- **Person 2:** «Useful. Voting alone and writing one reason per task made me think about the risky parts (browsers in CI, Docker-in-Docker), and it confirmed the task split I need for #42.»

**For next time:** estimate a story before anyone starts working on it, and keep the base score hidden until all cards are in (as we did), so it does not anchor the votes.
