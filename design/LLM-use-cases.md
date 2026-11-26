# LLM use cases (Group 3)

Two use cases, as required: one with simple MCP tool calling and one with an LLM agent. Both reuse the ideas proposed in the course and are adapted to our project (Pico W + SHT31 sensor, MQTT, web app).

| | UC1: Get recommendation | UC2: CI agent chooses the tests |
|---|---|---|
| Type | simple MCP tool calling | LLM agent |
| Actor | user of the dashboard | developer (push to GitLab) |
| Trigger | click on «Get recommendation» | new pipeline after a push |
| LLM | school LLM (LiteLLM, `qwen3.8:27b`) | school LLM (LiteLLM, `qwen3.8:27b`) |
| Status | implemented (T21-T23, tests T26) | implemented (#42, T25) |

## UC1: Get recommendation (simple MCP tool calling)

**Goal.** The user wants a short piece of advice on the room climate (e.g. "open the window", "the air is too dry"), based on the last readings of the sensor.

**Baseline without LLM.** The button «Get temperature» shows the last reading (`GET /misure`). The LLM is called only when the user clicks «Get recommendation».

**Precondition.** The Pico W publishes temperature and humidity about every 10 s and the backend has at least one reading. The MCP server sees it once the backend has saved `history.json` (every 10 s). In the first seconds after a start the MCP tools can still answer "no readings yet": the LLM gets this as the tool result and normally answers that there is no data yet. The backend uses the rule-based text only if the LLM gives no final answer within 5 calls.

**Main flow.**
1. The user clicks «Get recommendation» in the browser.
2. The browser calls `GET /raccomandazione?refresh=true` on the backend.
3. The backend (orchestrator) sends the prompt and the list of MCP tools to the LLM. The prompt contains **no readings**.
4. The LLM answers with a tool call, e.g. `assess_climate()` or `get_latest_readings(n=10)`.
5. The backend runs the tool through its MCP client; the MCP server reads the last readings (max. 100) and returns the result.
6. The backend sends the result back to the LLM. Steps 4-6 repeat until the LLM gives the final text (at most 5 LLM calls).
7. The backend returns the text to the browser, which shows it next to the chart, together with the tools that were used.

**Why it is "simple" tool calling.** The goal is fixed (one recommendation), the backend runs the loop and decides when it stops, and the tools only read data. The LLM only chooses which tool to call; it does not plan, and it changes nothing.

**MCP tools** (MCP server `pico-sensor`, read-only):

| Tool | Arguments | Result |
|---|---|---|
| `get_latest_readings` | `n`: integer, 1 to 100 | the last `n` readings, newest last |
| `assess_climate` | none | statistics of the last 100 readings (now, average, min, max, trend) + assessment + advice |

**Alternative flows.**
- LLM not reachable, timeout, `503`, or no final text after 5 calls: the backend writes a rule-based recommendation from the same statistics (`"source": "rules"`). The page always shows a recommendation.
- No readings yet: the page shows "No readings yet" (`"source": "none"`), the LLM is not called.
- Repeated clicks within 60 s: the backend returns the last answer, so the shared school LLM is not flooded.

**Constraints.**
- Only the backend talks to the LLM and to the MCP server. The LLM never reaches the readings or the MCP server by itself.
- The MCP server has no network port (it runs as a subprocess of the backend, stdio) and can only read the last 100 readings.
- The API key of the school LLM is only in `.env`, never in git.

## UC2: CI agent that chooses which tests to run (LLM agent)

**Goal.** After each branch push, an agent looks at what changed and decides which available test suites to run (firmware host tests, web unit / integration / end-to-end tests, or its own tests). It explains its choice in a short report. Small changes do not run every suite. The hardware-dependent on-target tests remain a separate opt-in job on the `pico-board` runner.

**Why it is an agent and not a single LLM call.** It has a goal, it decides by itself which tool to call next, it observes the results and repeats until it is done (loop), and it works inside guardrails. Unlike UC1, its decisions have effects: it plans which suites to run, it runs them, and its choice changes what the pipeline checks.

**Agent or algorithm?** Picking suites from the changed files is not, by itself, a reason for an agent. A fixed map "folder → suites" (GitLab `rules: changes`) does the same, deterministically and for free, and even a smarter map (source file → tests that use it) is still an algorithm. An agent is justified only when the steps cannot be fixed in advance: the next action depends on what the last step returned, and that result is unstructured (a test log, a free-text question). In UC2 this is step 5: after a failing suite the agent reads the log and decides whether to run another suite or stop and report. A script would need a branch for every possible failure. Where the path is always the same, the algorithm is the better choice, and it is also our fallback.

**Trigger.** A GitLab pipeline started by a push.

**Main flow.**
1. The pipeline starts the agent with the goal and the list of tools.
2. The agent reads the list of changed files.
3. The agent lists the available test suites and decides which ones are affected.
4. The agent runs the chosen suites and reads their result metadata.
5. If a result needs it (e.g. a failing web test after a change in `web/app/`), it can run one more related suite.
6. The agent writes a final report in the job log: which suites, why, results. The job fails if a suite fails.

**Tools** (ideally exposed by an MCP server in the CI job):

| Tool | What it does |
|---|---|
| `changed_files` | list of files changed by the push (`git diff`) |
| `list_suites` | test suites of the repository and the folders they cover |
| `run_suite` | runs one suite from the list (fixed commands only) |
| `read_result` | status and result metadata for a suite; full logs stay in CI artifacts and are not sent to the LLM |
| `read_memory` | lessons learned from past runs for the folders changed by the push (suites that often fail, suites skipped before a failure on `main`, flaky suites); read-only |

**Guardrails.**
- At most 12 tool calls, timeout per suite.
- `run_suite` only accepts suite names from `list_suites`; no free shell commands.
- A trusted path mapping adds any required suites omitted by the LLM; unknown paths and pushes to `main` run all suites. Recognized documentation-only changes can skip suites.
- If the LLM is not reachable or gives no valid plan: run **all** suites (safe fallback).
- No secrets or source contents in the prompt; `LLM_API_KEY` is a masked, unprotected CI/CD variable and only changed paths and test-result metadata are sent.
- Memory between pipelines is read-only advice for the LLM and can only add suites, never remove required ones (see **Memory** below).

**Memory (added after the professor's feedback of 26 Nov 2026, implemented in `tools/agent_memory.py`).** Prof. Ingram suggested considering the added value of a memory mechanism, so that the agent learns from past actions and their outcomes and improves its future decisions. Without memory every pipeline starts from zero: the agent cannot know that a change in `web/app/mcp_server.py` broke the frontend tests twice last week, or that a suite it skipped later failed on `main`.

Design:

- **What is stored.** After each run the agent appends one record to a small JSON file: commit SHA, branch, changed paths (paths only), selected suites with the reason, result per suite (pass / fail / timeout, duration) and, for pushes to `main`, whether a suite the agent had skipped on the feature branch failed after the merge (a "missed failure").
- **Where it is stored.** One shared file in the project's GitLab Package Registry (generic package `ci-agent-memory/1.0.0/memory.json`), so every runner and every branch reads and writes the same memory. At the start the agent job downloads it with `CI_JOB_TOKEN` (no extra secret; the token is not passed to the MCP server or the LLM) and at the end writes only its own record (`record.json`, job artifact). The upload is done by a separate small job, `agent-memory-sync`, with `resource_group: ci-agent-memory`: GitLab runs only one job of that group at a time in the whole project, so the download → merge (duplicates removed by record ID) → upload sequence of two pipelines can never overlap and no record is lost. The local copy `test-results/ci-agent/memory.json` is also kept in the CI cache (fallback if the registry is unreachable) and in the job artifacts. Records are written only in CI (`CI=true`). Only the last 200 records are kept; nothing is committed to git.
- **How the agent uses it.** A new read-only MCP tool `read_memory` returns, for the folders changed by the push (first two path components, e.g. `web/app`), aggregated lessons instead of raw records: "suite X failed in N of the last M runs that touched this folder" (at least 2 failures and 30 % of the last 20 related runs), "suite Y was skipped and the failure was found later on `main`", "suite Z is flaky (failed and then passed on the same commit)". The agent reads it before the LLM loop and passes the lessons to the LLM as context.
- **What changes in the decision.** Lessons can only make the selection safer: they add a suite that is often broken by these paths, or re-run once a suite that is known to be flaky before reporting a failure (if the re-run fails too, the job fails). The path guardrail stays the last word: memory never removes a suite required by the path mapping, and unknown paths still run all suites.
- **Learning loop.** Action (selected suites) → outcome (results, missed failures on `main`) → stored lesson → better selection next time. The report in the job log says which lessons were used.
- **Guardrails for memory.** Paths and result metadata only, no source code, logs or secrets (same rule as for the prompt). Lessons for unknown suites or with unknown actions are dropped. If the tool, the cache or the file is missing or invalid, the agent works as before, without memory.
- **How we check it helps.** Count, over the remaining pipelines, missed failures and suites run per push with and without `read_memory` (`FAKE_LLM=true` gives a deterministic baseline). Memory is worth keeping only if missed failures go down without running every suite.

**Note.** Both use cases are deliberate over-engineering for a project of this size, as discussed in the course: see the critical assessment in the design specification.
