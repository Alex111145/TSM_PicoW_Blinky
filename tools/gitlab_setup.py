import argparse
import base64
import getpass
import os
import subprocess
import sys
from urllib.parse import quote

import requests

LABELS = {
    "embedded": "#1f75cb",
    "web": "#108548",
    "test": "#9e5cc2",
    "ci-cd": "#e9be74",
    "design": "#6699cc",
    "chore": "#737278",
    "priority::high": "#dd2b0e",
    "priority::medium": "#ed9121",
    "priority::low": "#c1c1c1",
    "In Progress": "#428bca",
    "In Review": "#8fbc8f",
    "blocked": "#5843ad",
}

BOARD_LISTS = ["In Progress", "In Review"]

MILESTONES = {
    "v0.1-mvp": "Embedded MVP: SHT3x + WiFi + MQTT end-to-end, minimal data link (phases 2-5).",
    "v0.2-web": "Web app: chart + LLM recommendation on real data (phase 7).",
    "v1.0-submission": "Hand-in: design, tests and CI/CD green on main (phases 8-12).",
}

MILESTONE_DUE = {"v0.1-mvp": "2026-10-02", "v0.2-web": "2026-11-06", "v1.0-submission": "2026-12-01"}

DUE = {
    "1": "2026-10-02", "2": "2026-10-02", "3": "2026-10-02", "4": "2026-10-02", "5": "2026-10-02",
    "6": "2026-10-02", "6b": "2026-10-02", "6c": "2026-10-02", "7": "2026-09-25",
    "8": "2026-10-16", "10": "2026-10-30", "9": "2026-11-06",
    "11": "2026-10-16", "13": "2026-10-23", "13b": "2026-11-06", "11b": "2026-11-20", "19": "2026-11-27",
    "16": "2026-10-16", "12": "2026-10-30", "15": "2026-11-13", "14": "2026-11-20", "17": "2026-11-27",
    "18": "2026-11-27",
}

BRANCHES = ["embedded-mvp", "web-mvp", "docs-design", "tests-cicd"]

TICKETS = [
    ("1", "Toolchain setup (VS Code/CMake/Ninja/J-Link)", "1", "local", "all", "chore", "high", "v0.1-mvp", "In Progress",
     ["VS Code + Pico extension, CMake, Ninja, GNU Arm, J-Link software installed on every laptop",
      "`cmake --preset Release` builds TSM_PicoW_Sensor", "J-Link Commander finds the RP2040"]),
    ("2", "Build/flash course base project", "2", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["Release build without errors", "flash via J-Link: Verify successful", "logs visible on RTT and USB-CDC shell"]),
    ("3", "SHT3x driver + I2C read verification", "3", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["sensor found at I2C 0x44", "plausible values (room temperature, humidity 20-80 %RH)", "CRC checked"]),
    ("4", "WiFi setup (credentials in flash via shell, reconnect)", "4", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["credentials set from the USB-CDC shell, never in the code", "IP assigned after reboot", "automatic reconnect"]),
    ("5", "Local MQTT broker (Mosquitto + auth) install/test", "5", "web-mvp", "3", "web", "medium", "v0.2-web", "done",
     ["anonymous clients refused", "mosquitto_sub with user/password receives the Pico readings", "password file not committed"]),
    ("6", "MQTT client firmware - publish readings", "5", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["publishes pico/sensor/temperature and pico/sensor/humidity", "reconnects after broker restart"]),
    ("6b", "Minimal server + link with mini chart", "5-7", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["GET /misure returns the last 100 readings as JSON", "GET /api/history returns 10-min averages for 48 h", "Chart.js page"]),
    ("6c", "Firmware reliability (McuLib fixes, FreeRTOS freeze, watchdog)", "5", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["no freeze in a long run", "watchdog reboots the board if it stops publishing"]),
    ("7", "GitLab project, board, labels, milestones, first push", "6", "admin", "1", "chore", "high", "v0.1-mvp", "In Progress",
     ["project, members, board, labels, milestones and tickets created", "existing code pushed on embedded-mvp", "tag v0.1-mvp after review"]),
    ("8", "Backend + MQTT client + GET /misure", "7", "web-mvp", "3", "web", "high", "v0.2-web", "In Progress",
     ["decision: extend server.py or move to FastAPI", "GET /misure keeps the same JSON format", "broker host and credentials from environment variables"]),
    ("9", "Frontend HTML/JS + Chart.js", "7", "web-mvp", "3", "web", "medium", "v0.2-web", "In Progress",
     ["chart of temperature and humidity", "recommendation box next to the chart", "Pico/broker status visible"]),
    ("10", "GET /raccomandazione (LLM) + shown next to chart", "7", "web-mvp", "3", "web", "medium", "v0.2-web", "todo",
     ["prompt built from the last readings", "API key only in .env (listed in .env.example without value)", "text shown on the page"]),
    ("11", "Block diagram + responsibilities (design v1)", "8", "docs-design", "2", "design", "medium", "v1.0-submission", "todo",
     ["SHT3x - Pico W - WiFi - MQTT - web server - browser (+ LLM)", "2-3 lines per block", "brought to the formative feedback"]),
    ("11b", "Final design (C4 + deployment + sequence) after feedback", "8", "docs-design", "2", "design", "medium", "v1.0-submission", "blocked",
     ["uses the terminology of the Software Architecture course", "feedback of the formative session applied"]),
    ("12", "Dockerfile + docker-compose (web + Mosquitto)", "9", "tests-cicd", "4", "ci-cd", "medium", "v1.0-submission", "todo",
     ["docker compose up starts web + broker", "password file mounted, not copied into the image", "web reaches the broker as 'mosquitto'"]),
    ("13", "Embedded unit tests Unity/CTest (conversion, CRC, payload)", "10", "tests-cicd", "2", "test", "medium", "v1.0-submission", "todo",
     ["~4 tests in firmware/src/tests", "preset Test builds and ctest passes"]),
    ("13b", "Embedded tests executed on the board (CTest + J-Link)", "10", "tests-cicd", "2", "test", "medium", "v1.0-submission", "todo",
     ["the same tests run on the Pico W through J-Link", "result reported by CTest"]),
    ("14", "Web tests (pytest, ~4 tests of the required types)", "10", "tests-cicd", "4+3", "test", "medium", "v1.0-submission", "blocked",
     ["~4 tests of the types given in the course", "run in the CI test stage"]),
    ("15", "CI/CD web pipeline (build/test/deploy)", "11", "tests-cicd", "4", "ci-cd", "high", "v1.0-submission", "todo",
     ["stages build, test, deploy", "green on a clean commit", "jobs run only on web/** changes"]),
    ("16", "CI/CD embedded pipeline (build/deliver/test)", "11", "tests-cicd", "4", "ci-cd", "high", "v1.0-submission", "todo",
     ["build with preset Release", ".uf2/.elf as pipeline artifact", "test stage runs ctest"]),
    ("17", "Align embedded pipeline to Software Evolution", "12", "main", "4", "ci-cd", "low", "v1.0-submission", "blocked",
     ["follows the Software Evolution labs (self-hosted runner on the board)"]),
    ("18", "README (build, flash, run, configure) + .env.example", "-", "each branch", "all", "chore", "medium", "v1.0-submission", "todo",
     ["a new member can build, flash and run everything from the README", "no secret in the repo"]),
    ("19", "Final demo checklist + return the kit by the exam date", "-", "-", "2", "chore", "low", "v1.0-submission", "todo",
     ["demo checklist tested once end-to-end", "kit returned"]),
]


class GitLab:
    def __init__(self, url, token, dry):
        self.api = url.rstrip("/") + "/api/v4"
        self.s = requests.Session()
        self.s.headers["PRIVATE-TOKEN"] = token
        self.dry = dry

    def get(self, path, **params):
        r = self.s.get(self.api + path, params=params, timeout=30)
        r.raise_for_status()
        return r.json()

    def get_all(self, path, **params):
        out, page = [], 1
        while True:
            chunk = self.get(path, per_page=100, page=page, **params)
            out += chunk
            if len(chunk) < 100:
                return out
            page += 1

    def post(self, path, data):
        if self.dry:
            print("  [dry-run] POST", path, {k: v for k, v in data.items() if k != "description"})
            return {"id": 0, "iid": 0, "name": data.get("name", ""), "default_branch": "main"}
        r = self.s.post(self.api + path, json=data, timeout=30)
        if r.status_code >= 400:
            sys.exit(f"POST {path} -> {r.status_code}: {r.text}")
        return r.json()

    def put(self, path, data):
        if self.dry:
            print("  [dry-run] PUT", path, data)
            return {}
        r = self.s.put(self.api + path, json=data, timeout=30)
        if r.status_code >= 400:
            sys.exit(f"PUT {path} -> {r.status_code}: {r.text}")
        return r.json()


def find_project(gl, full_path):
    try:
        return gl.get("/projects/" + quote(full_path, safe=""))
    except requests.HTTPError as e:
        if e.response.status_code == 404:
            return None
        raise


def ensure_project(gl, args, me):
    ns_path = args.namespace or me["username"]
    full = f"{ns_path}/{args.name}"
    p = find_project(gl, full)
    if p:
        print("project exists:", p["web_url"])
        return p
    data = {"name": args.name, "path": args.name, "visibility": "private", "initialize_with_readme": not args.push,
            "merge_method": "merge", "remove_source_branch_after_merge": True,
            "description": "TSM Pico W IoT project: SHT3x sensor, MQTT, web app with LLM recommendations"}
    if args.namespace:
        data["namespace_id"] = gl.get("/namespaces/" + quote(args.namespace, safe=""))["id"]
    p = gl.post("/projects", data)
    print("project created:", p.get("web_url", full))
    return p


def git(repo, env, *cmd):
    r = subprocess.run(["git", "-C", repo, *cmd], env=env)
    return r.returncode == 0


def push_structure(gl, token, p, repo):
    if gl.dry:
        print("  [dry-run] push", repo, "->", p.get("http_url_to_repo", ""))
        return
    remote = p["http_url_to_repo"]
    auth = base64.b64encode(f"oauth2:{token}".encode()).decode()
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="1",
               GIT_CONFIG_KEY_0="http.extraHeader", GIT_CONFIG_VALUE_0=f"Authorization: Basic {auth}")
    if not git(repo, env, "remote", "get-url", "origin"):
        git(repo, env, "remote", "add", "origin", remote)
    if git(repo, env, "fetch", "origin", "main"):
        if not git(repo, env, "merge-base", "--is-ancestor", "FETCH_HEAD", "HEAD"):
            if not git(repo, env, "rebase", "-X", "theirs", "FETCH_HEAD"):
                sys.exit("rebase failed: resolve it in " + repo)
    if not git(repo, env, "push", "-u", "origin", "main"):
        sys.exit("push failed")
    print("structure pushed on main")


def ensure_labels(gl, pid):
    have = {l["name"]: l for l in gl.get_all(f"/projects/{pid}/labels")} if pid else {}
    for name, color in LABELS.items():
        if name not in have:
            have[name] = gl.post(f"/projects/{pid}/labels", {"name": name, "color": color})
            print("label:", name)
    return have


def ensure_milestones(gl, pid):
    have = {m["title"]: m for m in gl.get_all(f"/projects/{pid}/milestones")} if pid else {}
    for title, desc in MILESTONES.items():
        if title not in have:
            have[title] = gl.post(f"/projects/{pid}/milestones", {"title": title, "description": desc})
            print("milestone:", title)
    return have


def ensure_board(gl, pid, labels):
    boards = gl.get(f"/projects/{pid}/boards") if pid else []
    board = boards[0] if boards else gl.post(f"/projects/{pid}/boards", {"name": "Development"})
    have = {l["label"]["name"] for l in board.get("lists", []) if l.get("label")}
    for name in BOARD_LISTS:
        if name not in have:
            gl.post(f"/projects/{pid}/boards/{board['id']}/lists", {"label_id": labels[name]["id"]})
            print("board list:", name)


def ensure_branches(gl, pid, ref):
    have = {b["name"] for b in gl.get_all(f"/projects/{pid}/repository/branches")} if pid else set()
    for b in BRANCHES:
        if b not in have:
            gl.post(f"/projects/{pid}/repository/branches", {"branch": b, "ref": ref})
            print("branch:", b)


def parse_people(text):
    people = {}
    for part in filter(None, (text or "").split(",")):
        k, v = part.split("=", 1)
        people[k.strip()] = v.strip()
    return people


def resolve_users(gl, people):
    ids = {}
    for person, username in people.items():
        found = gl.get("/users", username=username)
        if not found:
            sys.exit(f"user not found: {username}")
        ids[person] = found[0]["id"]
    return ids


def ensure_members(gl, pid, ids, me_id):
    have = {m["id"] for m in gl.get_all(f"/projects/{pid}/members/all")} if pid else set()
    for uid in set(ids.values()):
        if uid not in have and uid != me_id:
            gl.post(f"/projects/{pid}/members", {"user_id": uid, "access_level": 40})
            print("member added:", uid)


def assignees_for(owner, ids):
    if owner == "all":
        return list(set(ids.values()))
    return [ids[p] for p in owner.split("+") if p in ids]


def description(t):
    num, title, phase, branch, owner, label, prio, ms, status, criteria = t
    who = "everyone" if owner == "all" else " + ".join(f"Person {p}" for p in owner.split("+"))
    lines = [f"**Phase:** {phase}  ", f"**Branch:** `{branch}`  ", f"**Owner:** {who}  ",
             f"**Priority:** {prio}", "", "### Acceptance criteria"]
    lines += [f"- [ ] {c}" for c in criteria]
    lines += ["", "### Definition of Done",
              "- [ ] code on the milestone branch, MR reviewed by someone who did not commit on it",
              "- [ ] pipeline green (once CI exists)", "- [ ] README / docs updated",
              "", "Source: TSM_PicoW_Master_Plan.pdf, Part 4."]
    return "\n".join(lines)


def ensure_issues(gl, pid, milestones, ids, done_state):
    have = {i["title"].split(" ", 1)[0]: i for i in gl.get_all(f"/projects/{pid}/issues", scope="all")} if pid else {}
    for t in TICKETS:
        num, title, phase, branch, owner, label, prio, ms, status, criteria = t
        key = f"T{num}"
        if key in have:
            continue
        labels = [label, f"priority::{prio}"]
        state = done_state if status == "done" else status
        if state in ("In Progress", "In Review", "blocked"):
            labels.append(state)
        data = {"title": f"{key} {title}", "description": description(t), "labels": ",".join(labels),
                "milestone_id": milestones[ms]["id"], "assignee_ids": assignees_for(owner, ids)}
        issue = gl.post(f"/projects/{pid}/issues", data)
        print(f"issue #{issue['iid']}: {key} {title}")


def ensure_due_dates(gl, pid, milestones):
    for title, due in MILESTONE_DUE.items():
        m = milestones[title]
        if m.get("due_date") != due:
            gl.put(f"/projects/{pid}/milestones/{m['id']}", {"due_date": due})
            print("milestone due:", title, due)
    issues = gl.get_all(f"/projects/{pid}/issues", scope="all") if pid else []
    for i in issues:
        num = i["title"].split(" ", 1)[0][1:]
        due = DUE.get(num)
        if due and i.get("due_date") != due:
            gl.put(f"/projects/{pid}/issues/{i['iid']}", {"due_date": due})
            print(f"issue due: T{num} {due}")


def stored_token(url):
    host = url.split("://", 1)[-1].strip("/")
    r = subprocess.run(["git", "credential", "fill"], input=f"protocol=https\nhost={host}\nusername=oauth2\n\n",
                       capture_output=True, text=True, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    for line in r.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://gitlab.switch.ch")
    ap.add_argument("--name", default="tsm-picow-iot")
    ap.add_argument("--namespace", help="group path; default = personal namespace")
    ap.add_argument("--project", help="existing project path, e.g. group/name (sets --namespace and --name)")
    ap.add_argument("--push", help="local repository to push on main before creating branches")
    ap.add_argument("--list", action="store_true", help="list your projects and exit")
    ap.add_argument("--people", help="1=user,2=user,3=user,4=user (GitLab usernames)")
    ap.add_argument("--done-state", default="In Progress", choices=["In Progress", "In Review"])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    token = os.environ.get("GITLAB_TOKEN") or stored_token(args.url) or getpass.getpass("GitLab personal access token (scope api): ")
    gl = GitLab(args.url, token, args.dry_run)
    me = gl.get("/user")
    print("logged in as", me["username"])

    if args.list:
        for pr in gl.get_all("/projects", membership="true", simple="true", order_by="last_activity_at"):
            print(" ", pr["path_with_namespace"])
        return
    if args.project:
        args.namespace, args.name = args.project.strip("/").rsplit("/", 1)

    people = parse_people(args.people)
    ids = resolve_users(gl, people)

    p = ensure_project(gl, args, me)
    pid = p["id"]
    if args.push:
        push_structure(gl, token, p, args.push)
        if pid:
            p = gl.get(f"/projects/{pid}")
    labels = ensure_labels(gl, pid)
    milestones = ensure_milestones(gl, pid)
    ensure_board(gl, pid, labels)
    ensure_branches(gl, pid, p.get("default_branch") or "main")
    ensure_members(gl, pid, ids, me["id"])
    ensure_issues(gl, pid, milestones, ids, args.done_state)
    ensure_due_dates(gl, pid, milestones)
    print("done:", p.get("web_url", ""))


if __name__ == "__main__":
    main()
