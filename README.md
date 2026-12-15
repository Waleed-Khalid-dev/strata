<div align="center">

<img src="assets/logo.png" alt="Strata Logo" width="112" />

# Strata

**Zero-idle autonomous AI agents on AWS Fargate — with live cloud browser viewing &amp; interactive human takeover.**

*Send plain-language tasks from Telegram. Strata boots an isolated ephemeral AWS Fargate sandbox with Playwright Chromium and Python, streams the live browser viewport so you can watch or take over at any moment, pauses proactively with screenshots when a decision is needed, publishes live HTTPS apps &amp; Excel reports, and shuts down to **$0.00/hr idle**.*

<p>
  <a href="https://github.com/Waleed-Khalid-dev/strata/actions/workflows/ci-cd.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/Waleed-Khalid-dev/strata/ci-cd.yml?style=flat-square&label=CI%2FCD&labelColor=09090B&logo=githubactions&logoColor=white" alt="CI/CD Status" />
  </a>
  <a href="https://github.com/Waleed-Khalid-dev/strata/actions/workflows/build-agent.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/Waleed-Khalid-dev/strata/build-agent.yml?style=flat-square&label=ECR%20Build&labelColor=09090B&logo=docker&logoColor=white" alt="ECR Agent Build" />
  </a>
  <img src="https://img.shields.io/badge/Tests-24%20Passing-18181B?style=flat-square&labelColor=09090B&logo=pytest&logoColor=white" alt="24 Unit Tests Passing" />
  <img src="https://img.shields.io/badge/Python-3.12-18181B?style=flat-square&labelColor=09090B&logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/AWS%20CDK-v2%20%285%20Stacks%29-18181B?style=flat-square&labelColor=09090B&logo=amazonwebservices&logoColor=white" alt="AWS CDK v2" />
  <img src="https://img.shields.io/badge/AWS%20Services-15-18181B?style=flat-square&labelColor=09090B" alt="15 AWS Services" />
  <img src="https://img.shields.io/badge/ECS%20Fargate-%240%2Fhr%20Idle-18181B?style=flat-square&labelColor=09090B" alt="ECS Fargate Zero Idle" />
  <img src="https://img.shields.io/badge/Browser-Playwright-18181B?style=flat-square&labelColor=09090B&logo=playwright&logoColor=white" alt="Playwright" />
  <img src="https://img.shields.io/badge/LLM-Gemini%203.5%20Flash--Lite-18181B?style=flat-square&labelColor=09090B&logo=google&logoColor=white" alt="Gemini 3.5 Flash-Lite" />
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-18181B?style=flat-square&labelColor=09090B" alt="MIT License" />
  </a>
</p>

<p>
  <a href="#problem-statement">Problem</a> &bull;
  <a href="#solution--key-features">Solution</a> &bull;
  <a href="#demo--visual-showcase">Demo</a> &bull;
  <a href="#technology-stack">Stack</a> &bull;
  <a href="#architecture">Architecture</a> &bull;
  <a href="#setup-instructions">Setup</a> &bull;
  <a href="#deployment--cicd">CI/CD</a> &bull;
  <a href="#roadmap">Roadmap</a> &bull;
  <a href="#acknowledgements">Acknowledgements</a>
</p>

<br />

<img src="assets/social-card.png" alt="Strata — Zero-idle autonomous AI agents on AWS Fargate" width="100%" />

</div>

---

## Problem Statement

Modern chat assistants generate text and code snippets, then stop. Running real autonomous agents—ones that drive a full browser across multi-page workflows, generate Excel workbooks, publish live websites, and execute scheduled monitors—breaks down under conventional cloud hosting in four ways:

1. **Always-On Idle Waste:** Keeping an EC2 instance, VNC server, and NAT Gateway running 24/7 costs `$45–$80/month` even when zero tasks are running.
2. **Unsafe Shared Sandboxes:** Running browser automation and arbitrary generated Python scripts on a persistent host leaks cookies, files, and credentials between runs.
3. **Blind Black-Box Execution:** Standard background agents give users zero visibility while running—and fail silently or hallucinate when hitting a login wall, CAPTCHA, or ambiguous product choice (like two tied items at the same price).
4. **Fragile Unbounded Loops:** Without atomic webhook deduplication, per-user daily caps, tool-call budgets, and state-machine timeouts, a single Telegram retry or stuck popup can burn through cloud credits.

### Always-On Agent Hosting vs. Strata Zero-Idle Ephemeral Architecture

| Dimension | Conventional Always-On Hosting (EC2 + NAT + VNC) | Strata (`us-west-2` Serverless + Ephemeral Fargate) |
|---|---|---|
| **Idle Compute Cost** | `~$45–$80 / month` (24/7 EC2 + `$32/mo` NAT Gateway) | **`$0.00 / hr` idle** (`0` always-on servers, `0` NAT Gateways) |
| **Per-Task Cost** | Sunk fixed hourly burn | **`~$0.00023–$0.00060` per task** (billed strictly per second) |
| **Sandbox Isolation** | Shared OS, shared `/tmp`, lingering Chrome profiles | **Fresh per-task Fargate container**, destroyed on exit |
| **Live Visibility & Takeover** | Requires always-on WebSocket/VNC daemon & open ports | **Serverless S3 JPEG stream + DynamoDB control queue** (`GET /live/{task_id}`) |
| **Ambiguity & Login Handling** | Guesses, fails, or loops until timeout | **Proactive auto-screenshot pause (`WAITING_HUMAN`)** + natural Telegram auto-reply or live `(x, y)` takeover |
| **Retry & Spend Safety** | Manual scripting | **Double-layer idempotency** (DynamoDB + SFN `name=task_id`), `30/day` atomic cap, `35`-step / `720s` guards |

---

## Solution & Key Features

**Strata** combines serverless AWS orchestration with disposable per-task **AWS ECS Fargate** sandboxes so every Telegram prompt gets a clean cloud computer with headless Playwright Chromium, Python 3.12, `openpyxl`, S3 artifacts, and DynamoDB KV memory—then tears down to `$0.00/hr` immediately on completion.

### Core Feature Pillars

#### 1. Live Cloud Browser & Interactive Human Takeover
- **Real-Time Viewport Streaming (`GET /live/{task_id}`):** Every Playwright action uploads a fast viewport JPEG (`~40 KB`) to private S3 (`live/{task_id}/frame.jpg`) and appends timestamped action logs in DynamoDB, refreshed flicker-free every `900ms` with **zero always-on streaming servers**.
- **Take Over & Hand Back Mid-Task:** Click **Take Over Browser** at any moment to pause the agent (`control_mode=HUMAN`) and directly click exact `(x, y)` coordinates, type text, press keys (`Enter`/`Tab`/`Backspace`), scroll, or navigate URLs inside the live Fargate Chromium browser. Click **Hand Back to Agent** and Strata reads the updated DOM and finishes the goal seamlessly.
- **Proactive Clarification with Auto-Screenshots:** On ties (e.g., two `$15.99` shirts in different colors), login walls, 2FA/OTPs, or CAPTCHAs, Strata calls `request_human_help(reason)`—sending a live Telegram photo of the current page, pausing up to 5 minutes (`WAITING_HUMAN`), and automatically routing any plain-text reply in Telegram back into the live sandbox.
- **Instant Drop / Cancel (`/stop`):** Send `/stop` in Telegram or click **Drop Task** in the live console to cleanly abort and shut down Fargate immediately.

#### 2. Zero-Idle Ephemeral Sandbox Engine
- **Per-Task Isolated Containers:** Fresh `1 vCPU / 2 GB` ECS Fargate task (`agent/Dockerfile`) per job inside a public-only VPC (**0 NAT Gateways**, outbound-only Security Group), guaranteed `0` lingering running tasks after completion.
- **Thread-Pinned Playwright Session:** All 8 browser tools (`open_url`, `page_text`, `extract_table`, `fill`, `click`, `press`, `wait_for`, `screenshot`), live JPEG capture, human actions, and teardown execute on one dedicated `ThreadPoolExecutor(max_workers=1)`, eliminating greenlet cross-thread shutdown crashes.
- **Hard Guardrails:** Atomic `30 tasks/day` cap per chat, SQS `max_concurrency=3`, `TaskBudget` (`35` tool calls / `540s` wall-clock), Step Functions `720s` hard timeout, and path-traversal protection across file and S3 site tools.

#### 3. Rich Telegram Delivery, Scheduling & Observability
- **Clean HTML & Native Media:** Converts LLM Markdown to safe Telegram HTML, collapses long STS S3 presigned URLs into compact clickable links (`View confirmation.png`), disables duplicate previews, attaches inline buttons (`Watch Live Browser`, `Open Live Website`, `Open Strata Dashboard`), and delivers proof screenshots via `sendPhoto` and `.xlsx`/`.csv` files via `sendDocument`.
- **Live Step-by-Step Progress Edits:** Edits one Telegram status message in place (`Sandbox ready` &rarr; `Step 4/35: Filling form input...` &rarr; `Finished in 16.8s (14 tools, ~$0.0002)`).
- **Recurring Schedules + Persistent KV Memory:** `/schedule HH:MM <prompt>` registers timezone-aware **EventBridge Scheduler** cron rules (`Asia/Karachi`) backed by `strata-kv` (`kv_get`/`kv_set`).
- **CloudWatch EMF Telemetry & SNS Alerts:** Emits stdout Embedded Metric Format metrics under namespace `Strata` (`TaskDuration`, `TaskSuccess`, `ToolCalls`, `TaskCostUSD`) to `strata-dashboard`, wired to confirmed SNS email alarms (`strata-dlq-not-empty`, `strata-workflow-failed`, `strata-ingest-errors`).

### Telegram Commands Cheat Sheet

| Command | Behavior |
|---|---|
| `<any plain-language task>` | Queues an autonomous Fargate task with an instant **`Watch Live Browser`** button (`30/day` cap) |
| `<plain text while paused>` | Automatically routes straight to your active `WAITING_HUMAN` task without needing `/reply` |
| `/live` | Sends a clickable **`Watch & Take Over Live Browser`** button for your latest task |
| `/reply <text>` | Explicitly sends a decision or instruction to an active/paused task |
| `/stop` | Immediately drops and shuts down your currently running task |
| `/dashboard` | Opens the live serverless Strata Control Plane Web Dashboard |
| `/status` | Shows latest task ID, status, and timestamp |
| `/schedule HH:MM <prompt>` | Creates a daily EventBridge Scheduler cron task (`Asia/Karachi`) |
| `/schedules` / `/unschedule <id>` | Lists or removes active scheduled tasks |
| `/cost` | Reports today's UTC task count and estimated AWS Fargate spend |
| `/start` / `/help` | Shows bot status and command reference |

### HTTP API & Live Takeover Endpoints (`strata-http-api`)

| Method & Path | Lambda Handler | Purpose |
|---|---|---|
| `POST /telegram` | `strata-ingest` | Signed Telegram webhook intake (`X-Telegram-Bot-Api-Secret-Token` HMAC), dedupe, commands & SQS enqueue |
| `GET /sites/{proxy+}` | `strata-sites` | HTTPS proxy streaming private S3 `sites/{task_id}/*` websites (`BLOCK_ALL` bucket) |
| `GET /dashboard` | `strata-dashboard` | Serves the dark-mode Strata Control Plane Web UI |
| `GET /api/dashboard` | `strata-dashboard` | JSON telemetry feed (task summary, recent runs, artifacts, schedules, KV keys) |
| `GET /live/{task_id}` | `strata-dashboard` | Serves the interactive Live Cloud Browser & Takeover Console |
| `GET /api/live/{task_id}/state` | `strata-dashboard` | Polled every `900ms` for status, `control_mode`, URL, action log, and agent questions |
| `GET /api/live/{task_id}/frame` | `strata-dashboard` | Streams live viewport JPEG bytes from private S3 `live/{task_id}/frame.jpg` |
| `POST /api/live/{task_id}/control` | `strata-dashboard` | Accepts `takeover`, `resume`, `cancel`, and live browser `action` (`click`, `type`, `press`, `scroll`, `goto`, `back`) |

---

## Technology Stack

| Layer | Technology & Version | Rationale |
|---|---|---|
| **Orchestration** | AWS Step Functions (Standard) + Amazon SQS (+ DLQ) | Visual execution graph, native `ecs:runTask.sync`, exact-once name idempotency, `720s` timeout for 5-min human takeover |
| **Compute Sandbox** | AWS ECS Fargate (`1 vCPU / 2 GB`, Public VPC) | Isolated per-task Linux + Chromium sandbox at `$0.00/hr` idle and **0 NAT Gateways** |
| **Edge & Live Web UI** | Amazon API Gateway HTTP API (v2) + AWS Lambda (`Python 3.12`) | Sub-second Telegram webhooks, private S3 HTTPS site proxy, serverless `/dashboard` & `/live/{task_id}` console |
| **Agent Framework** | Strands Agents SDK (`strands-agents[gemini] 1.69+`) | Structured `@tool` registration, multi-turn tool loop, token telemetry, pluggable model adapter |
| **LLM Inference** | Google Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) | Fast, reliable tool calling behind AWS Secrets Manager (`strata/llm`) with 429 exponential backoff |
| **Browser Automation** | Playwright (`1.65+`, headless Chromium) + `openpyxl 3.1.5` | Real DOM interaction, thread-pinned cleanup, live JPEG streaming, interactive takeover & native `.xlsx` generation |
| **State & Storage** | Amazon DynamoDB (`PAY_PER_REQUEST`, 5 tables) + Amazon S3 (`BLOCK_ALL`) | Serverless persistence with atomic dedupe/caps, 7-day auto-expiring private artifacts & live frames |
| **Scheduling & Ops** | EventBridge Scheduler + CloudWatch (Logs/EMF/Alarms) + SNS | Timezone-aware (`Asia/Karachi`) cron rules, custom business metrics, dashboard & confirmed email alerts |
| **IaC, Testing & CI/CD** | AWS CDK v2 (`aws-cdk-lib 2.278+`), `pytest 9.2`, GitHub Actions, `matplotlib` | Reproducible 5-stack rebuild, `24` unit tests, automated ECR builds & evaluation charts |

---

## Architecture

### System Flow (15 AWS Services Across 5 CDK Stacks)

```mermaid
flowchart TB
    User["User on Telegram (@Strataabot) & Browser"]
    GHA["GitHub Actions CI/CD\n(24 pytest + cdk synth + ECR Docker push)"]

    subgraph AWS["AWS Cloud (us-west-2) — 5 CDK Stacks ($0/hr Idle)"]
        subgraph API["StrataApiStack"]
            APIGW["API Gateway HTTP API\n(strata-http-api)"]
            Ingest["Lambda: strata-ingest\n(HMAC auth, dedupe, 30/day cap,\nauto-reply, /live /stop /schedule /cost)"]
            Sites["Lambda: strata-sites\n(HTTPS proxy GET /sites/{proxy+})"]
            Dash["Lambda: strata-dashboard\n(GET /dashboard & Live Browser\nGET/POST /live/{task_id})"]
        end

        subgraph Core["StrataCoreStack"]
            SQS["SQS: strata-tasks\n(+ strata-tasks-dlq)"]
            DDB["DynamoDB (5 Tables)\nupdates · tasks · conversations\nschedules · kv"]
            S3["S3 Private Bucket\n(BLOCK_ALL, 7-day expiry\nartifacts/ · sites/ · live/)"]
            SM["Secrets Manager\n(strata/telegram, strata/llm)"]
            SSM["SSM Parameter Store\n(/strata/allowed_chat_ids)"]
            EBS["EventBridge Scheduler\n(Asia/Karachi cron)"]
        end

        subgraph Workflow["StrataWorkflowStack"]
            Starter["Lambda: strata-starter\n(batch=1, max_concurrency=3,\nidempotent StartExecution)"]
            SFN["Step Functions (Standard)\nstrata-task-workflow (720s timeout)\nMarkRunning -> RunAgent -> Notify -> MarkDone\nCatch -> MarkFailed -> NotifyFailed"]
            Notify["Lambda: strata-notify\n(HTML, compact links, sendPhoto,\nsendDocument + CloudWatch EMF)"]
        end

        subgraph Compute["StrataComputeStack (0 NAT Gateways)"]
            ECR["ECR: strata-agent"]
            Fargate["Ephemeral ECS Fargate Task\n(1 vCPU / 2 GB, Public Subnet + Outbound SG)\nStrands + Playwright + openpyxl\nLive Frames + Human Takeover Loop"]
        end

        subgraph Obs["StrataObsStack"]
            CW["CloudWatch Dashboard\n(strata-dashboard) & 3 Alarms"]
            SNS["SNS Topic: strata-alerts\n(Confirmed Email)"]
        end
    end

    Gemini["Google Gemini API\n(gemini-3.5-flash-lite)"]
    Web["Target Websites\n(saucedemo.com, books.toscrape.com, etc.)"]

    User -->|"POST /telegram"| APIGW
    User -->|"GET /sites/*, /dashboard, /live/*"| APIGW
    APIGW --> Ingest
    APIGW --> Sites
    APIGW --> Dash
    Sites -->|"read sites/*"| S3
    Dash -->|"read live/*"| S3
    Dash -->|"state & takeover controls"| DDB
    Ingest --> DDB
    Ingest --> SSM
    Ingest --> SM
    Ingest --> SQS
    Ingest -->|"/schedule"| EBS
    EBS -->|"cron trigger"| SQS

    SQS --> Starter
    Starter -->|"StartExecution(name=task_id)"| SFN
    SFN -->|"ecs:runTask.sync"| Fargate
    ECR -->|"pull :latest"| Fargate
    Fargate -->|"tool calls"| Gemini
    Fargate -->|"Playwright"| Web
    Fargate -->|"sites, artifacts & live frames"| S3
    Fargate -->|"answer, metrics, kv & takeover poll"| DDB
    Fargate -->|"live edits & help photos"| SM

    SFN --> Notify
    Notify --> DDB
    Notify --> SM
    Notify -->|"HTML + Photos + Files + Buttons"| User
    Notify -->|"EMF Metrics"| CW
    CW --> SNS

    GHA -->|"docker push"| ECR
```

### Request Lifecycle & Double-Layer Idempotency

1. **Webhook Intake (`POST /telegram`):** `strata-ingest` validates `X-Telegram-Bot-Api-Secret-Token` with constant-time `hmac.compare_digest`, verifies `/strata/allowed_chat_ids` in SSM, and atomically claims `update_id` in `strata-updates` (`attribute_not_exists(update_id)`, 24h TTL). Duplicate Telegram retries return `200 {"ok": true, "duplicate": true}` immediately.
2. **Smart Routing & Rate Limiting:** If the user's latest task is `WAITING_HUMAN`, plain messages route directly as its human reply without spawning a new container. Otherwise, an atomic daily counter (`MAX_DAILY_TASKS=30`) guards spend, `strata-ingest` replies with a clickable **`Watch Live Browser`** button (saving `status_message_id`), inserts `QUEUED` in `strata-tasks`, and enqueues to SQS.
3. **Idempotent Orchestration:** `strata-starter` consumes SQS (`batch_size=1`, `max_concurrency=3`), loads recent chat turns from `strata-conversations`, and calls `StartExecution(name=task_id)`. Standard Step Functions enforces exact-once execution-name idempotency (`ExecutionAlreadyExists` is safely ignored).
4. **Live Ephemeral Execution:** Step Functions runs `MarkRunning` &rarr; `RunAgent` (`ecs:runTask.sync`, `720s` timeout). Inside Fargate, `agent/main.py` streams `live/{task_id}/frame.jpg` after every browser action, edits the Telegram progress message live, checks DynamoDB before every tool call for **Take Over** (`control_mode=HUMAN`) or **Drop Task** (`cancel_requested=True`), handles proactive `request_human_help` pauses, writes results to DynamoDB, closes Chromium cleanly in `finally`, and exits `0`.
5. **Rich Delivery & Observability:** `strata-notify` computes Fargate cost, formats clean Telegram HTML (compacting S3 presigned URLs), sends inline buttons + `sendPhoto` + `sendDocument`, updates the progress message with duration/tool/cost stats, and emits CloudWatch EMF metrics. Any unhandled error routes through `Catch States.ALL -> MarkFailed -> NotifyFailed -> CloudWatch Alarm -> SNS Email`.

### AWS CDK Stack Breakdown (`us-west-2`)

```text
StrataCoreStack ──► StrataApiStack ──► StrataComputeStack ──► StrataWorkflowStack ──► StrataObsStack
```

| Stack | Key Resources | Responsibility |
|---|---|---|
| `StrataCoreStack` | 5 DynamoDB tables, SQS + DLQ, Private S3 (`BLOCK_ALL`, 7-day expiry), SSM parameter, Scheduler IAM role, Secrets refs | Stateful data, durable queueing, artifact storage & secrets isolation |
| `StrataApiStack` | HTTP API (`strata-http-api`), `strata-ingest`, `strata-sites`, `strata-dashboard` Lambdas | Telegram webhook, HTTPS private S3 site proxy, Control Plane & Live Browser Takeover API |
| `StrataComputeStack` | Public-only VPC (**0 NAT Gateways**), outbound-only SG, ECS Cluster, ECR repo, Fargate TaskDefinition (`1 vCPU / 2 GB`) | Zero-idle ephemeral container runtime |
| `StrataWorkflowStack` | Standard Step Functions (`strata-task-workflow`, `720s`), `strata-starter`, `strata-notify` Lambdas | Durable orchestration, retries/catch, Telegram delivery & EMF metrics |
| `StrataObsStack` | CloudWatch Dashboard (`strata-dashboard`), 3 Alarms, SNS `strata-alerts` | Live telemetry & automated email alerting |

### DynamoDB Data Model (`PAY_PER_REQUEST`)

| Table | Keys | Indexes / TTL | Purpose |
|---|---|---|---|
| `strata-updates` | PK: `update_id` (S) | TTL: `ttl` (24h) | Atomic Telegram webhook deduplication |
| `strata-tasks` | PK: `task_id` (S) | GSI: `chat-created-index` (`chat_id` + `created_at`) | Task lifecycle (`QUEUED`, `RUNNING`, `WAITING_HUMAN`, `AGENT_DONE`, `DONE`, `FAILED`), live takeover state/actions, answer, artifacts, metrics, cost, daily counters |
| `strata-conversations` | PK: `chat_id` (S), SK: `ts` (S) | TTL: `ttl` (30d) | Rolling multi-turn conversation memory |
| `strata-schedules` | PK: `chat_id` (S), SK: `schedule_id` (S) | — | Active EventBridge Scheduler definitions (`Asia/Karachi`) |
| `strata-kv` | PK: `chat_id` (S), SK: `key` (S) | — | Persistent key-value memory across scheduled runs |

### Repository Directory Tree

```text
Strata/
├── agent/                          # Ephemeral Fargate agent container
│   ├── Dockerfile                  # Python 3.12-slim + libatomic1 + Playwright Chromium + openpyxl
│   ├── main.py                     # Container entrypoint, live Telegram edits, S3 frame streaming & takeover checks
│   ├── prompts.py                  # Persistent, proactive system prompt & formatting guardrails
│   ├── requirements.txt            # Agent runtime dependencies
│   └── tools/
│       ├── artifacts.py            # save_artifact (presigned S3) & publish_site (HTTPS /sites/)
│       ├── browser_tools.py        # Thread-pinned Playwright BrowserSession, 8 tools, JPEG capture & human actions
│       ├── budget.py               # Shared 35-call / 540s wall-clock guard + TaskCancelled hook
│       ├── code_tools.py           # Sandboxed write_file, read_file, list_files, run_python
│       ├── human.py                # Stretch A: request_human_help (auto-screenshot + 5-min live takeover loop)
│       └── kv.py                   # Persistent DynamoDB kv_get / kv_set tools
├── services/                       # AWS Lambda microservices (Python 3.12)
│   ├── common/                     # Config cache, DynamoDB helpers, JSON logging, Telegram HTML/photo/doc/edit API
│   ├── ingest/                     # POST /telegram webhook, auto-reply routing, /live, /stop & slash commands
│   ├── sites/                      # GET /sites/{proxy+} HTTPS private S3 proxy
│   ├── dashboard/                  # GET /dashboard Control Plane & GET/POST /live/{task_id} interactive browser console
│   ├── scheduler_cmds/             # /schedule, /schedules, /unschedule (EventBridge Scheduler)
│   ├── starter/                    # SQS -> idempotent Step Functions StartExecution
│   └── notify/                     # Step Functions -> compact HTML/photos/docs/buttons + CloudWatch EMF
├── infra/                          # AWS CDK v2 (Python) IaC
│   ├── app.py                      # 5-stack CDK entrypoint (us-west-2)
│   ├── costs.yaml                  # Reconciled Fargate & Gemini unit pricing reference
│   └── stacks/                     # core_stack, api_stack, compute_stack, workflow_stack, obs_stack
├── eval/                           # Automated live Step Functions evaluation harness & chart generator
│   ├── scenarios.yaml              # S1–S4 prompts & deterministic checks
│   ├── run_eval.py                 # Live benchmark runner -> CSV logs
│   ├── plot_results.py             # Generates eval_summary.md & eval_charts.png (matplotlib)
│   └── results/                    # Raw timestamped S1–S4 benchmark CSVs
├── tests/                          # Unit test suite (pytest, 24/24 passing)
├── scripts/                        # Operational utilities (set_webhook.py, gate checks)
├── assets/                         # Swiss monochrome vector logo, social preview banner & verified screenshots
├── docs/                           # Complete documentation hub (see docs/COMPLETE_PROJECT_GUIDE.md)
└── .github/workflows/
    ├── ci-cd.yml                   # Automated pytest + cdk synth (+ optional cdk deploy)
    └── build-agent.yml             # Automated agent pytest + Docker build + Amazon ECR push
```

### Real-World Cloud Engineering Pivots

Deploying on a real student AWS account exposed four hard account quota/entitlement constraints. Each was engineered around with zero capability loss and logged with empirical evidence in [docs/DECISIONS.md](docs/DECISIONS.md):

1. **Bedrock AgentCore (`0.0` quota, Support denied) &rarr; Ephemeral ECS Fargate (`ecs:runTask.sync`):** Preserved per-task isolation and `$0/hr` idle cost while enabling custom live JPEG streaming & browser takeover.
2. **Bedrock Nova (`0.0` quota) &rarr; Google Gemini 3.5 Flash-Lite (`strata/llm`):** Swapped only the Strands model adapter via Secrets Manager while keeping 15 core AWS services native.
3. **CloudFront (unverified-account block) &rarr; API Gateway `GET /sites/{proxy+}` (`strata-sites` Lambda):** Preserved HTTPS static hosting and private S3 `BLOCK_ALL` at `$0` idle.
4. **CodeBuild (`0.0` concurrent builds) &rarr; GitHub Actions:** Automated `24` unit tests, `cdk synth`, and ECR Docker pushes at `$0` CI cost.

---

## Setup Instructions

### Prerequisites

- **Python 3.12+**
- **Node.js 20+** and **AWS CDK CLI** (`npm install -g aws-cdk`)
- **AWS CLI v2** configured with a profile (default: `strata`, region: `us-west-2`)
- A **Telegram Bot Token** from `@BotFather`
- A **Google AI Studio API Key** for `gemini-3.5-flash-lite`

### 1. Clone & Install Dependencies

**Windows (PowerShell):**
```powershell
git clone https://github.com/Waleed-Khalid-dev/strata.git
cd strata
python -m venv .venv
.venv\Scripts\pip install -r agent/requirements.txt pytest aws-cdk-lib constructs pyyaml requests matplotlib
```

**macOS / Linux (Bash):**
```bash
git clone https://github.com/Waleed-Khalid-dev/strata.git
cd strata
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r agent/requirements.txt pytest aws-cdk-lib constructs pyyaml requests matplotlib
```

### 2. Run Unit Tests Locally

```powershell
.venv\Scripts\python.exe -m pytest -v
```

Expected: **`24 passed`** across `tests/test_agent_tools.py`, `tests/test_ingest.py`, `tests/test_sites.py`, and `tests/test_workflow_services.py`.

### 3. Secrets & Runtime Environment Reference

Never commit secrets to git. Populate two JSON secrets in **AWS Secrets Manager (`us-west-2`)**:

| Secret / Parameter | Store | Schema / Value | Consumers |
|---|---|---|---|
| `strata/telegram` | Secrets Manager | `{"bot_token": "<TOKEN>", "webhook_secret": "<SECRET>"}` | `strata-ingest`, `strata-notify`, Fargate `TaskRole` |
| `strata/llm` | Secrets Manager | `{"api_key": "<GEMINI_KEY>", "model_id": "gemini-3.5-flash-lite"}` | Fargate `TaskRole` |
| `/strata/allowed_chat_ids` | SSM Parameter Store | Comma-separated authorized Telegram chat IDs | `strata-ingest` |

**CDK-Injected Runtime Variables (zero manual `.env` needed in cloud):**

| Variable | Injected Into | Default / Source |
|---|---|---|
| `AWS_REGION` | All Lambdas & Fargate | `us-west-2` |
| `TASKS_TABLE`, `UPDATES_TABLE`, `SCHEDULES_TABLE`, `KV_TABLE` | Lambdas & Fargate | `StrataCoreStack` DynamoDB table names |
| `ARTIFACT_BUCKET`, `SITE_BASE_URL`, `DASHBOARD_URL` | `sites`, `dashboard`, `notify`, Fargate | `StrataCoreStack` & `StrataApiStack` outputs |
| `MAX_DAILY_TASKS` | `strata-ingest` | `30` |
| `LLM_MODEL` | Fargate container | `gemini-3.5-flash-lite` |

### 4. Bootstrap, Synthesize & Deploy All 5 CDK Stacks

```powershell
cd infra
cdk bootstrap --profile strata
cdk synth --profile strata
cdk deploy --all --require-approval never --profile strata
cd ..
```

### 5. Register Telegram Webhook & Allowlist Your Chat

```powershell
.venv\Scripts\python.exe scripts/set_webhook.py
```

Send `/start` to your bot—it replies with `Not authorized. Your chat id is <YOUR_CHAT_ID>`. Add that ID to `/strata/allowed_chat_ids` in SSM Parameter Store (`us-west-2`), then send `/help` or `/dashboard`.

---

## Deployment & CI/CD

Strata uses two automated **GitHub Actions** workflows (configure `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in GitHub Repository Secrets):

| Workflow | Trigger | Actions |
|---|---|---|
| [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) | Every push / PR to `main`, plus `workflow_dispatch` | Runs `pytest -v` (`24` tests) and `cdk synth --quiet` across all 5 stacks; optional manual `cdk deploy --all` |
| [`.github/workflows/build-agent.yml`](.github/workflows/build-agent.yml) | Push to `main` touching `agent/**`, plus `workflow_dispatch` | Runs unit tests, builds `agent/Dockerfile`, and pushes `:latest` and `:<short-sha>` to Amazon ECR (`us-west-2`) |

### Available Scripts & Commands

| Command | Purpose |
|---|---|
| `.venv\Scripts\python.exe -m pytest -v` | Run full 24-test unit suite |
| `cd infra && cdk synth --profile strata` | Validate all 5 CloudFormation templates |
| `cd infra && cdk deploy --all --profile strata` | Deploy or update all AWS stacks |
| `.venv\Scripts\python.exe scripts/set_webhook.py` | Bind Telegram webhook to `StrataApiStack` |
| `.venv\Scripts\python.exe eval/run_eval.py --scenarios S1 S2 S3 S4 --runs 1` | Run live end-to-end Step Functions evaluation |
| `.venv\Scripts\python.exe eval/plot_results.py` | Regenerate `docs/report/eval_summary.md` & `eval_charts.png` |

### Cost Breakdown & Complete `$0.00` Teardown

Unit rates are tracked in [infra/costs.yaml](infra/costs.yaml) (`last_checked: 2026-12-13`):

| Cost Component | Rate | Typical Usage |
|---|---|---|
| **Idle Compute & NAT Gateways** | `$0.00 / hr` | **0** always-on servers, **0** NAT Gateways |
| **ECS Fargate (`1 vCPU / 2 GB`, `us-west-2`)** | `$0.00001371 / sec` | `~$0.00023–$0.00060` per task |
| **Google Gemini 3.5 Flash-Lite** | Free tier (`$0.00` within 15 RPM / 500 RPD) | `$0.00` during dev & demos |
| **Fixed Monthly Overhead** | Secrets Manager (`$0.80/mo`) + ECR (`~$0.07/mo`) | `< $1.00 / month` |

```powershell
# Post-grading teardown (see docs/demo-script.md for full secret/ECR cleanup)
cd infra
cdk destroy --all --force --profile strata
```

### Troubleshooting Playbook

| Symptom | Root Cause | Fix |
|---|---|---|
| Telegram bot silent | Webhook URL/secret mismatch or chat ID not allowlisted | Run `scripts/set_webhook.py` and verify `/strata/allowed_chat_ids` in SSM |
| HTTP `429` in Fargate logs | Gemini free-tier `15 RPM` burst limit | Built-in exponential backoff in `agent/main.py`; pace batch evals with `--delay-sec 8` |
| `greenlet.error` on container exit | Playwright sync API closed from a different thread | Fixed in `agent/tools/browser_tools.py` via single-thread `ThreadPoolExecutor` |
| Giant raw S3 URL in Telegram | STS temporary credentials add `x-amz-security-token` | Compacted automatically into clean HTML hyperlinks in `services/notify/handler.py` |
| `pytest` fails on bracketed Windows path | Parent folder name contains `[` `]` | Configured `testpaths = ["tests"]` in `pyproject.toml` |

---

## Demo & Visual Showcase

### Visual Gallery

<table>
  <tr>
    <td width="50%" align="center">
      <img src="assets/screenshots/live-browser-takeover.png" alt="Strata Live Cloud Browser and Interactive Takeover Console" width="100%" />
      <br />
      <em><b>Live Cloud Browser &amp; Interactive Takeover (<code>GET /live/{task_id}</code>)</b> — Watch Fargate Chromium act in real time, click <b>Take Over Browser</b> to click/type/scroll directly inside the cloud browser, then click <b>Hand Back to Agent</b> to resume seamlessly.</em>
    </td>
    <td width="50%" align="center">
      <img src="assets/screenshots/telegram-proactive-decision.png" alt="Proactive Human-in-the-Loop Decision with Live Screenshot in Telegram" width="100%" />
      <br />
      <em><b>Proactive Human Decisions &amp; Auto-Screenshots</b> — When facing ambiguity (two tied $15.99 shirts), Strata pauses automatically, sends a live screenshot of the store, and waits for a natural plain-text reply or browser takeover before checkout.</em>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="assets/screenshots/dashboard.png" alt="Strata Live Control Plane Dashboard" width="100%" />
      <br />
      <em><b>Strata Control Plane Dashboard (<code>GET /dashboard</code>)</b> — Serverless dark-mode telemetry tracking live task states, success rate, avg Fargate runtime, estimated spend, Replay/Watch Live links, active schedules &amp; KV memory ($0/hr idle).</em>
    </td>
    <td width="50%" align="center">
      <img src="assets/screenshots/s2-live-site.png" alt="Autonomous HTTPS Website Publishing (Scenario S2)" width="100%" />
      <br />
      <em><b>Autonomous Web App Publishing (Scenario S2)</b> — Responsive dark-mode site generated from scratch, uploaded to private S3 (<code>BLOCK_ALL</code>), and served live over HTTPS via <code>GET /sites/{task_id}/index.html</code>.</em>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="assets/screenshots/s1-checkout-proof.png" alt="Autonomous E-Commerce Checkout Proof Screenshot" width="100%" />
      <br />
      <em><b>Verified Execution Proof (Scenario S1)</b> — Captured inside Fargate Playwright Chromium upon reaching <code>Checkout: Complete!</code> and delivered directly into Telegram chat as a native photo alongside compact hyperlinks.</em>
    </td>
    <td width="50%" align="center">
      <img src="assets/screenshots/eval-charts.png" alt="Strata End-to-End Evaluation Benchmarks (S1–S4)" width="100%" />
      <br />
      <em><b>End-to-End Evaluation (S1–S4)</b> — 100% pass rate (12/12 live Step Functions runs), p50/p95 latency including Fargate cold start, and $0.00023–$0.00060 average Fargate compute cost per task.</em>
    </td>
  </tr>
</table>

### 5-Minute Live Demo Flow

Full timing, terminal checks, and copy-paste prompts live in [docs/demo-script.md](docs/demo-script.md):

1. **Zero-Idle Hook (`0:00–0:40`):** Open `/dashboard` + run `aws ecs list-tasks --desired-status RUNNING` &rarr; `[]` (`$0.00/hr` idle).
2. **Live Cloud Browser + Audience Decision (`0:40–2:10`):** Trigger the tied `$15.99` shirts task, open **`Watch Live Browser`** on the projector, pause on the live photo prompt, type the room's pick in plain text, and watch Strata finish checkout live (`Checkout: Complete!`).
3. **Live Interactive Web App Publish (`2:10–3:25`):** Generate & publish an interactive dark-mode **Cloud Cost Calculator** web app (`EC2 + NAT vs Ephemeral Fargate`) and tap **`Open Live Website`**.
4. **Native `.xlsx` Delivery + Scheduled Cron (`3:25–4:15`):** Open the S3 Excel attachment directly in Telegram and show `/schedule`, `/schedules`, `/unschedule`, and `/cost`.
5. **Cloud Proof & Mic-Drop (`4:15–5:00`):** Show Step Functions green graph, CloudWatch `strata-dashboard` EMF metrics, GitHub Actions CI/CD, and `aws ecs list-tasks` back at `[]`.

### Measured End-to-End Benchmarks (S1–S4)

| Scenario | Capability | Live Runs | Pass Rate | p50 E2E (s) | p95 E2E (s) | Avg Agent (s) | Avg Tool Calls | Avg Fargate Cost |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **S1** | Autonomous shopping on `saucedemo.com` (cheapest item: Sauce Labs Onesie) | 5 / 5 | **100%** | 91.81 | 97.38 | 20.94 | 14.0 | **$0.000287** |
| **S2** | Build & publish dark-themed static website over HTTPS `/sites/` | 1 / 1 | **100%** | 85.64 | 85.64 | 19.32 | 3.0 | **$0.000265** |
| **S3** | Scrape `books.toscrape.com` Travel, sort, build `.xlsx`, upload S3 | 5 / 5 | **100%** | 117.66 | 128.18 | 43.45 | 13.6 | **$0.000595** |
| **S4** | Scheduled `Asia/Karachi` price monitor + `strata-kv` memory | 1 / 1 (+1 live cron) | **100%** | 85.62 | 85.62 | 16.59 | 4.0 | **$0.000227** |

**Sample Live Evaluation Output (`eval/run_eval.py`):**
```text
[S1] run 1/1 -> task=eval-s1-a784b5bf success=True (ok) e2e=91.81s agent=16.54s tools=14 tokens=40270 cost=$0.000227
[S2] run 1/1 -> task=eval-s2-0594fea3 success=True (ok) e2e=85.64s agent=19.32s tools=3  tokens=24713 cost=$0.000265
[S3] run 1/1 -> task=eval-s3-5cc7c11e success=True (ok) e2e=129.34s agent=53.85s tools=19 tokens=175942 cost=$0.000738
[S4] run 1/1 -> task=eval-s4-ca1ca4bf success=True (ok) e2e=85.62s agent=16.59s tools=4  tokens=16154 cost=$0.000227
Remaining RUNNING tasks in strata-cluster: 0
```

---

## Roadmap & Documentation

- [x] **Phase 0–2:** Workstation, IAM/MFA, AWS credit gates, `us-west-2` pivot & Telegram chat loop (`v0-chat-loop`)
- [x] **Phase 3–4:** Ephemeral Fargate agent, HTTPS S2 site proxy, Step Functions Standard workflow & failure/idempotency tests (`v1-pipeline`)
- [x] **Phase 5–6:** Thread-pinned Playwright browser tools (`100%` S1 & S3, `v2-browser`, DG-5 PASS) + EventBridge Scheduler (`Asia/Karachi`) & KV memory
- [x] **Phase 7–9:** CloudWatch EMF metrics, `strata-dashboard`, confirmed SNS email alarms, GitHub Actions CI/CD & S1–S4 evaluation charts
- [x] **Phase 10 (Stretch A):** Live Cloud Browser (`GET /live/{task_id}`), Interactive Takeover, Proactive Auto-Screenshot Decisions, Natural Auto-Reply, `/stop` Cancel & Live Control Plane Dashboard
- [x] **Phase 11:** Architecture diagram, Head-to-Tail Project Guide & Viva Bible, CS471 report draft, 5-minute demo script & Swiss monochrome GitHub showcase

All design records, engineering logs, and course deliverables live inside [`docs/`](docs/INDEX.md):

- [docs/COMPLETE_PROJECT_GUIDE.md](docs/COMPLETE_PROJECT_GUIDE.md) — **Master head-to-tail project bible & viva defense Q&A** (all 15 AWS services in Plain English + exact code mapping, secrets, lifecycles & 18 viva Q&As)
- [docs/INDEX.md](docs/INDEX.md) — Guide to every document in the repository
- [docs/architecture.md](docs/architecture.md) — System architecture diagram & trade-offs
- [docs/DECISIONS.md](docs/DECISIONS.md) — Architecture Decision Records (ADRs) & AWS quota pivots
- [docs/timeline.md](docs/timeline.md) — Chronological engineering & debugging diary
- [docs/demo-script.md](docs/demo-script.md) — 5-minute live demo walkthrough & teardown plan
- [docs/report/report_draft.md](docs/report/report_draft.md) — Full 9-section CS471 final report draft

---

## Author & Contributions

Built by **Waleed Khalid** — **CS471 Cloud Computing**, National University of Technology (**NUTECH**), Islamabad.

- **Cloud Infrastructure & DevOps:** 5-stack AWS CDK v2 IaC (`us-west-2`), zero-idle public VPC + Fargate architecture, CloudWatch EMF telemetry, SNS alerting, and GitHub Actions CI/CD + ECR pipelines.
- **Autonomous Agent & Live Takeover:** Strands + Gemini runtime, thread-pinned Playwright Chromium engine, live S3 JPEG viewport streaming, interactive browser takeover loop, proactive screenshot clarification, and automated evaluation harness.

---

## License

This project is released under the **MIT License** — see [`LICENSE`](LICENSE) for full terms.

---

## Acknowledgements

Strata stands on the shoulders of the following open-source projects, SDKs, and cloud platforms:

| Component | Project / Provider | Usage |
|---|---|---|
| **Infrastructure as Code** | [AWS CDK v2](https://github.com/aws/aws-cdk) | Declarative Python provisioning for all 5 AWS stacks |
| **Agent SDK** | [Strands Agents SDK](https://github.com/strands-agents/sdk-python) | Tool-calling loop, `@tool` bindings & token telemetry |
| **Browser Engine** | [Playwright for Python](https://playwright.dev/python/) | Headless Chromium automation, DOM locators & live frame capture |
| **LLM Inference** | [Google Gemini API](https://ai.google.dev/) (`gemini-3.5-flash-lite`) | Multi-step planning, DOM reasoning & code/HTML generation |
| **AWS Python SDK** | [Boto3](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html) | Runtime DynamoDB, S3, SQS, Step Functions, Secrets Manager & Scheduler calls |
| **Excel Generation** | [openpyxl](https://openpyxl.readthedocs.io/) | Native `.xlsx` workbook synthesis in Scenario S3 |
| **Testing & Charts** | [pytest](https://docs.pytest.org/) & [Matplotlib](https://matplotlib.org/) | 24-test unit suite & automated S1–S4 evaluation visualizations |
| **Chat Interface** | [Telegram Bot API](https://core.telegram.org/bots/api) | Webhook intake, HTML messaging, live message edits, `sendPhoto` & `sendDocument` |

<div align="center">
<sub>Crafted with zero idle compute &middot; AWS <code>us-west-2</code> &middot; MIT License</sub>
</div>
