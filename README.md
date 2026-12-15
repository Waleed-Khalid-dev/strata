<div align="center">

<img src="assets/logo.png" alt="Strata Logo" width="112" />

# Strata

**Zero-idle autonomous AI agents on AWS Fargate — with live cloud browser viewing & interactive human takeover.**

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
  <img src="https://img.shields.io/badge/ECS%20Fargate-%240%2Fhr%20Idle-18181B?style=flat-square&labelColor=09090B" alt="ECS Fargate Zero Idle" />
  <img src="https://img.shields.io/badge/Browser-Playwright-18181B?style=flat-square&labelColor=09090B&logo=playwright&logoColor=white" alt="Playwright" />
  <img src="https://img.shields.io/badge/LLM-Gemini%203.5%20Flash--Lite-18181B?style=flat-square&labelColor=09090B&logo=google&logoColor=white" alt="Gemini 3.5 Flash-Lite" />
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-18181B?style=flat-square&labelColor=09090B" alt="MIT License" />
  </a>
</p>

<p>
  <a href="#visual-showcase">Showcase</a> &bull;
  <a href="#key-features">Features</a> &bull;
  <a href="#architecture">Architecture</a> &bull;
  <a href="#benchmarks--evaluation">Benchmarks</a> &bull;
  <a href="#getting-started">Quick Start</a> &bull;
  <a href="#deployment--cicd">CI/CD</a> &bull;
  <a href="#roadmap">Roadmap</a> &bull;
  <a href="#documentation">Docs</a>
</p>

<br />

<img src="assets/social-card.png" alt="Strata — Zero-idle autonomous AI agents on AWS Fargate" width="100%" />

</div>

---

## Why Strata?

Standard chat assistants output text and stop. Running genuine autonomous agents—ones that navigate multi-page websites, let humans take over logins or CAPTCHAs live, synthesize Excel workbooks, deploy live web apps, and execute scheduled cloud monitors—typically requires always-on EC2 instances, VNC servers, and NAT Gateways costing `$40–$80/month` even when nobody is using them.

**Strata** delivers that entire cloud-browser agent experience at **`$0.00/hr` idle compute**. Every task sent to Telegram (`@Strataabot`) passes through a sub-second serverless ingress (API Gateway + Lambda + atomic DynamoDB deduplication + SQS), enters an idempotent **AWS Step Functions (Standard)** workflow, and spins up a fresh, single-task **AWS ECS Fargate** container (`1 vCPU / 2 GB`) inside a public-only VPC (**0 NAT Gateways**). Inside that sandbox, a **Strands Agents** runtime powered by **Google Gemini 3.5 Flash-Lite** drives headless Playwright Chromium, Python, S3, and DynamoDB KV memory—streaming live browser frames to a serverless takeover console (`GET /live/{task_id}`), messaging clean HTML + proof screenshots + Excel attachments back to Telegram, and terminating immediately on exit.

---

## Visual Showcase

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
      <em><b>Proactive Human Decisions &amp; Auto-Screenshots</b> — When facing ambiguity (e.g., two tied $15.99 shirts), Strata pauses automatically, sends a live screenshot of the store, and waits for a natural plain-text reply or browser takeover before completing checkout.</em>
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

---

## Key Features

### Live Cloud Browser & Interactive Human Takeover
- **Real-Time Browser Streaming (`GET /live/{task_id}`):** Every Playwright action pushes a compressed viewport JPEG (`~40 KB`) to private S3 (`live/{task_id}/frame.jpg`) and appends a timestamped log entry in DynamoDB, rendered flicker-free every `900ms` with **zero always-on VNC/WebSocket servers**.
- **Take Over & Hand Back Mid-Task:** Click **Take Over Browser** at any moment to pause the agent (`control_mode=HUMAN`) and directly click exact `(x, y)` coordinates, type text, press keys (`Enter`/`Tab`/`Backspace`), scroll, or navigate URLs inside the live Fargate Chromium session. Click **Hand Back to Agent** and Strata inspects the updated DOM and continues seamlessly.
- **Proactive Clarification with Auto-Screenshots:** On ambiguous ties (e.g., two products at the same price), login walls, 2FA/OTPs, or CAPTCHAs, Strata calls `request_human_help(reason)`—automatically capturing and sending a live Telegram photo of the page, pausing up to 5 minutes (`WAITING_HUMAN`), and routing any plain-text reply in Telegram directly back into the running sandbox.
- **Instant Cancellation (`/stop`):** Send `/stop` in Telegram or click **Drop Task** in the live console to cleanly abort and terminate the Fargate container immediately.

### Zero-Idle Ephemeral Sandbox Architecture
- **Per-Task Isolated Containers:** Each job boots a fresh `1 vCPU / 2 GB` ECS Fargate container (`agent/Dockerfile`) with Python 3.12, headless Playwright Chromium, `openpyxl`, and `/tmp/strata-work/<task_id>`, exiting cleanly to **`$0.00/hr` idle** with **0 NAT Gateways**.
- **Thread-Pinned Playwright Engine:** All 8 browser tools (`open_url`, `page_text`, `extract_table`, `fill`, `click`, `press`, `wait_for`, `screenshot`), live frame capture, human input execution, and teardown are pinned to a single dedicated `ThreadPoolExecutor(max_workers=1)`, eliminating greenlet cross-thread shutdown crashes.
- **Multi-Layer Cost & Safety Guardrails:** Atomic `30 tasks/day` per-chat cap, SQS `max_concurrency=3`, `TaskBudget` (`35` tool calls / `540s` wall-clock), Step Functions `720s` hard timeout, and path-traversal protection across file and S3 site tools.

### Rich Telegram Delivery, Scheduling & Observability
- **Clean HTML & Native Media:** Converts LLM Markdown to safe Telegram HTML, collapses long S3 presigned URLs into neat clickable links (`View confirmation.png`), disables duplicate link previews, attaches inline action buttons (`Watch Live Browser`, `Open Live Website`, `Open Strata Dashboard`), and delivers proof screenshots via `sendPhoto` and `.xlsx`/`.csv` files via `sendDocument`.
- **Live Step-by-Step Progress Edits:** Edits a single Telegram status message in place as the container starts and calls tools (`Sandbox ready` &rarr; `Step 4/35: Filling form input...` &rarr; `Finished in 16.8s (14 tools, ~$0.0002)`).
- **Recurring Tasks + Persistent KV Memory:** `/schedule HH:MM <prompt>` creates timezone-aware **EventBridge Scheduler** rules (`Asia/Karachi`) backed by `strata-kv` (`kv_get`/`kv_set`) for stateful monitoring across stateless container runs.
- **Full CloudWatch Telemetry & SNS Alerts:** Emits CloudWatch Embedded Metric Format (EMF) custom metrics under namespace `Strata` (`TaskDuration`, `TaskSuccess`, `ToolCalls`, `TaskCostUSD`) to `strata-dashboard`, with confirmed SNS email alarms (`strata-dlq-not-empty`, `strata-workflow-failed`, `strata-ingest-errors`).

### Telegram Commands Reference

| Command | Behavior |
|---|---|
| `<any plain-language task>` | Queues an autonomous Fargate task with an instant **`Watch Live Browser`** button (30/day atomic cap) |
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

1. **Webhook Intake (`POST /telegram`):** `strata-ingest` verifies `X-Telegram-Bot-Api-Secret-Token` with `hmac.compare_digest`, checks `/strata/allowed_chat_ids` in SSM, and atomically claims `update_id` in `strata-updates` (`attribute_not_exists(update_id)`, 24h TTL). Duplicate Telegram retries return `200 {"ok": true, "duplicate": true}` immediately.
2. **Smart Routing & Rate Limiting:** If the user's latest task is `WAITING_HUMAN`, plain messages route directly as its human reply without spawning a new container. Otherwise, an atomic daily counter (`MAX_DAILY_TASKS=30`) guards spend, `strata-ingest` replies with a clickable **`Watch Live Browser`** button (saving `status_message_id`), inserts `QUEUED` in `strata-tasks`, and pushes to SQS.
3. **Idempotent Orchestration:** `strata-starter` consumes SQS (`batch_size=1`, `max_concurrency=3`), loads recent chat turns from `strata-conversations`, and calls `StartExecution(name=task_id)`. Standard Step Functions rejects duplicate names (`ExecutionAlreadyExists`), guaranteeing exact-once execution.
4. **Live Ephemeral Execution:** Step Functions runs `MarkRunning` &rarr; `RunAgent` (`ecs:runTask.sync`, `720s` timeout). Inside Fargate, `agent/main.py` streams `live/{task_id}/frame.jpg` after every browser action, edits the Telegram progress message live, checks DynamoDB before every tool call for **Take Over** (`control_mode=HUMAN`) or **Drop Task** (`cancel_requested=True`), handles proactive `request_human_help` pauses, writes final results to DynamoDB, closes Chromium cleanly in `finally`, and exits `0`.
5. **Rich Delivery & Telemetry:** `strata-notify` computes Fargate cost, converts Markdown to clean Telegram HTML (compacting S3 presigned URLs), sends inline buttons + `sendPhoto` + `sendDocument`, updates the progress message with duration/tool/cost stats, and emits CloudWatch EMF metrics. Any unhandled error routes to `Catch States.ALL -> MarkFailed -> NotifyFailed -> CloudWatch Alarm -> SNS Email`.

### AWS CDK Stack Breakdown (`us-west-2`)

| Stack | Key Resources | Responsibility |
|---|---|---|
| `StrataCoreStack` | 5 DynamoDB tables, SQS + DLQ, Private S3 (`BLOCK_ALL`, 7-day expiry), SSM parameter, Scheduler IAM role, Secrets refs | Stateful data, durable queueing, artifact storage, and secrets isolation |
| `StrataApiStack` | HTTP API (`strata-http-api`), `strata-ingest`, `strata-sites`, `strata-dashboard` Lambdas | Telegram webhook, HTTPS private S3 site proxy, Control Plane & Live Browser Takeover API |
| `StrataComputeStack` | Public-only VPC (**0 NAT Gateways**), outbound-only SG, ECS Cluster, ECR repo, Fargate TaskDefinition (`1 vCPU / 2 GB`) | Zero-idle ephemeral container runtime |
| `StrataWorkflowStack` | Standard Step Functions (`strata-task-workflow`, `720s`), `strata-starter`, `strata-notify` Lambdas | Durable orchestration, retries/catch, Telegram delivery, and EMF metrics |
| `StrataObsStack` | CloudWatch Dashboard (`strata-dashboard`), 3 Alarms, SNS `strata-alerts` | Live telemetry and automated email alerting |

### DynamoDB Data Model (`PAY_PER_REQUEST`)

| Table | Keys | Indexes / TTL | Purpose |
|---|---|---|---|
| `strata-updates` | PK: `update_id` (S) | TTL: `ttl` (24h) | Atomic Telegram webhook deduplication |
| `strata-tasks` | PK: `task_id` (S) | GSI: `chat-created-index` (`chat_id` + `created_at`) | Task lifecycle (`QUEUED`, `RUNNING`, `WAITING_HUMAN`, `AGENT_DONE`, `DONE`, `FAILED`), live takeover state/actions, answer, artifacts, metrics, cost, daily counters |
| `strata-conversations` | PK: `chat_id` (S), SK: `ts` (S) | TTL: `ttl` (30d) | Rolling multi-turn conversation memory |
| `strata-schedules` | PK: `chat_id` (S), SK: `schedule_id` (S) | — | Active EventBridge Scheduler definitions (`Asia/Karachi`) |
| `strata-kv` | PK: `chat_id` (S), SK: `key` (S) | — | Persistent key-value memory across scheduled runs |

### Directory Structure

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

---

## Tech Stack

| Layer | Technology | Rationale |
|---|---|---|
| **Orchestration** | AWS Step Functions (Standard) + Amazon SQS (+ DLQ) | Visual console graph, native `ecs:runTask.sync`, exact-once name idempotency, 720s timeout for human takeover |
| **Compute Sandbox** | AWS ECS Fargate (`1 vCPU / 2 GB`, Public VPC) | Isolated per-task Linux + Chromium sandbox at `$0.00/hr` idle and **0 NAT Gateways** |
| **Edge & Live Web UI** | Amazon API Gateway HTTP API + AWS Lambda (Python 3.12) | Sub-second Telegram webhooks, private S3 HTTPS site proxy, serverless `/dashboard` & `/live/{task_id}` console |
| **Agent & Browser** | Strands Agents SDK + Playwright Chromium + `openpyxl` | Structured tool calling, real DOM interaction, live JPEG streaming, interactive takeover, native `.xlsx` generation |
| **LLM Inference** | Google Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) | Fast, reliable tool calling behind a Secrets Manager-backed pluggable adapter |
| **State & Storage** | Amazon DynamoDB (`PAY_PER_REQUEST`) + Amazon S3 (`BLOCK_ALL`) | Serverless persistence with atomic dedupe/caps, 7-day auto-expiring private artifacts, and live browser frames |
| **Scheduling & Ops** | EventBridge Scheduler + CloudWatch EMF + SNS | Timezone-aware (`Asia/Karachi`) cron rules, custom business metrics, dashboard, and confirmed email alerts |
| **IaC & CI/CD** | AWS CDK v2 (Python) + GitHub Actions + Amazon ECR | Full reproducible 5-stack rebuild with automated `pytest`, `cdk synth`, and ECR image builds |

---

## Benchmarks & Evaluation

All four core scenarios were executed end-to-end through AWS Step Functions (`eval/run_eval.py`) against live external targets and validated with deterministic checks (order confirmation text, HTTP `200` site HTML verification, HTTP `200` `.xlsx` download check, and DynamoDB KV state):

| Scenario | Capability | Live Runs | Pass Rate | p50 E2E (s) | p95 E2E (s) | Avg Agent (s) | Avg Tool Calls | Avg Fargate Cost |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **S1** | Autonomous shopping on `saucedemo.com` (cheapest item: Sauce Labs Onesie) | 5 / 5 | **100%** | 91.81 | 97.38 | 20.94 | 14.0 | **$0.000287** |
| **S2** | Build & publish dark-themed static website over HTTPS `/sites/` | 1 / 1 | **100%** | 85.64 | 85.64 | 19.32 | 3.0 | **$0.000265** |
| **S3** | Scrape `books.toscrape.com` Travel, sort, build `.xlsx`, upload S3 | 5 / 5 | **100%** | 117.66 | 128.18 | 43.45 | 13.6 | **$0.000595** |
| **S4** | Scheduled `Asia/Karachi` price monitor + `strata-kv` memory | 1 / 1 (+1 live cron) | **100%** | 85.62 | 85.62 | 16.59 | 4.0 | **$0.000227** |

- **Cold-Start Trade-off:** End-to-end time (`85–129 s`) consists of ~`65–74 s` for on-demand Fargate provisioning + pulling the `686 MB` Chromium image from ECR, plus `16–54 s` of actual agent execution—trading cold start for `$0.00/hr` idle cost.
- **Zero Orphaned Compute:** Every benchmark verified `0` remaining `RUNNING` tasks in `strata-cluster`.
- **Interactive Takeover & Proactive Decisions:** Live-verified both manual browser login takeover (`cd71f87e`: direct clicks, typing & seamless agent hand-back) and proactive two-shirt ambiguity resolution with auto-screenshot (`abd74521`).

---

## Real-World Cloud Engineering Pivots

Deploying on a real student AWS account exposed four hard account quota/entitlement constraints. Each was engineered around with zero capability loss and documented with empirical evidence in [docs/DECISIONS.md](docs/DECISIONS.md):

1. **Bedrock AgentCore (`0.0` quota, Support denied) &rarr; Ephemeral ECS Fargate (`ecs:runTask.sync`):** Preserved per-task container isolation and `$0/hr` idle cost while enabling custom live JPEG streaming & browser takeover.
2. **Bedrock Nova (`0.0` quota) &rarr; Google Gemini 3.5 Flash-Lite (`strata/llm`):** Swapped only the Strands model adapter via Secrets Manager while keeping 15 core AWS services native.
3. **CloudFront (unverified-account block) &rarr; API Gateway `GET /sites/{proxy+}` (`strata-sites` Lambda):** Preserved HTTPS static hosting and private S3 `BLOCK_ALL` at `$0` idle.
4. **CodeBuild (`0.0` concurrent builds) &rarr; GitHub Actions:** Automated `24` unit tests, `cdk synth`, and ECR Docker pushes at `$0` CI cost.

---

## Getting Started

### Prerequisites

- **Python 3.12+**
- **Node.js 20+** and **AWS CDK CLI** (`npm install -g aws-cdk`)
- **AWS CLI v2** configured with a profile (default: `strata`, region: `us-west-2`)
- A **Telegram Bot Token** from `@BotFather`
- A **Google AI Studio API Key** for `gemini-3.5-flash-lite`

### 1. Clone & Install Dependencies

```powershell
git clone https://github.com/Waleed-Khalid-dev/strata.git
cd strata

python -m venv .venv
.venv\Scripts\pip install -r agent/requirements.txt pytest aws-cdk-lib constructs pyyaml requests matplotlib
```

### 2. Run Unit Tests Locally

```powershell
.venv\Scripts\python.exe -m pytest -v
```

Expected: **`24 passed`** across `tests/test_agent_tools.py`, `tests/test_ingest.py`, `tests/test_sites.py`, and `tests/test_workflow_services.py`.

### 3. Store Secrets in AWS Secrets Manager (`us-west-2`)

Never commit secrets to git. Create two JSON secrets in `us-west-2`:

| Secret Name | JSON Schema | Description |
|---|---|---|
| `strata/telegram` | `{"bot_token": "<BOTFATHER_TOKEN>", "webhook_secret": "<RANDOM_SECRET>"}` | Bot credentials & webhook header secret |
| `strata/llm` | `{"api_key": "<GEMINI_API_KEY>", "model_id": "gemini-3.5-flash-lite"}` | Google Gemini API key & model ID |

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

Send `/start` to your bot—it replies with `Not authorized. Your chat id is <YOUR_CHAT_ID>`. Add your chat ID to SSM Parameter `/strata/allowed_chat_ids` (`us-west-2`), then send `/help` or `/dashboard`.

---

## Deployment & CI/CD

Strata runs two automated **GitHub Actions** workflows (configure `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in GitHub Repository Secrets):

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

---

## Cost Breakdown & Teardown

Unit rates are tracked in [infra/costs.yaml](infra/costs.yaml) (`last_checked: 2026-12-13`):

| Cost Component | Rate | Typical Usage |
|---|---|---|
| **Idle Compute & NAT Gateways** | `$0.00 / hr` | **0** always-on servers, **0** NAT Gateways |
| **ECS Fargate (`1 vCPU / 2 GB`, `us-west-2`)** | `$0.00001371 / sec` | `~$0.00023–$0.00060` per task |
| **Google Gemini 3.5 Flash-Lite** | Free tier (`$0.00` within 15 RPM / 500 RPD) | `$0.00` during dev & demos |
| **Fixed Monthly Overhead** | Secrets Manager (`$0.80/mo`) + ECR (`~$0.07/mo`) | `< $1.00 / month` |

### Complete `$0.00` Teardown

```powershell
cd infra
cdk destroy --all --force --profile strata
```

Then remove retained secrets (`strata/telegram`, `strata/llm`) with `--force-delete-without-recovery`, delete ECR repo `strata-agent` if retained, and confirm `$0.00/day` in Cost Explorer after 48 hours. See [docs/demo-script.md](docs/demo-script.md) for exact teardown commands.

---

## Troubleshooting

| Symptom | Root Cause | Fix |
|---|---|---|
| Telegram bot silent | Webhook URL/secret mismatch or chat ID not allowlisted | Run `scripts/set_webhook.py` and verify `/strata/allowed_chat_ids` in SSM |
| HTTP `429` in Fargate logs | Gemini free-tier `15 RPM` burst limit | Built-in exponential backoff in `agent/main.py`; pace batch evals with `--delay-sec 8` |
| `greenlet.error` on container exit | Playwright sync API closed from a different thread | Fixed in `agent/tools/browser_tools.py` via single-thread `ThreadPoolExecutor` |
| Giant raw S3 URL in Telegram | STS temporary credentials add `x-amz-security-token` | Compacted automatically into clean HTML hyperlinks in `services/notify/handler.py` |
| `pytest` fails on bracketed Windows path | Parent folder name contains `[` `]` | Configured `testpaths = ["tests"]` in `pyproject.toml` |

---

## Roadmap

- [x] **Phase 0:** Workstation, Python 3.12 `.venv`, AWS IAM/MFA & public repo hygiene
- [x] **Phase 1:** Feasibility gates, AWS credit validation & `us-west-2` Fargate pivot
- [x] **Phase 2:** Telegram webhook ingress, deduplication, allowlist & chat loop (`v0-chat-loop`)
- [x] **Phase 3:** Ephemeral Fargate agent container, code/artifact tools & HTTPS S2 web publishing
- [x] **Phase 4:** AWS Step Functions Standard workflow, idempotent SQS starter & failure tests (`v1-pipeline`)
- [x] **Phase 5:** Headless Playwright browser tools, S1 & S3 100% benchmarks (`v2-browser`, DG-5 PASS)
- [x] **Phase 6:** EventBridge Scheduler (`Asia/Karachi`) + DynamoDB KV memory (S4 live verified)
- [x] **Phase 7:** CloudWatch EMF custom metrics, `strata-dashboard`, confirmed SNS email alarms & `/cost`
- [x] **Phase 8:** GitHub Actions CI/CD (`pytest`, `cdk synth`, ECR Docker image builds)
- [x] **Phase 9:** Automated live evaluation harness, CSV logs & `matplotlib` charts
- [x] **Phase 10 (Stretch A):** Muse-style Live Cloud Browser (`GET /live/{task_id}`), Interactive Takeover, Proactive Auto-Screenshot Decisions, Natural Auto-Reply, `/stop` Cancel & Live Control Plane Dashboard
- [x] **Phase 11:** Architecture diagram, Head-to-Tail Project Guide & Viva Bible, CS471 report draft, 5-minute demo script & Swiss monochrome GitHub showcase

---

## Documentation

All design records, engineering logs, and course deliverables live inside [`docs/`](docs/INDEX.md):

- [docs/COMPLETE_PROJECT_GUIDE.md](docs/COMPLETE_PROJECT_GUIDE.md) — **Master head-to-tail project bible & viva defense Q&A** (all 15 AWS services in Plain English + exact code mapping, secrets, lifecycles & 18 viva Q&As)
- [docs/INDEX.md](docs/INDEX.md) — Guide to every document in the repository
- [docs/architecture.md](docs/architecture.md) — System architecture diagram & trade-offs
- [docs/ROADMAP.md](docs/ROADMAP.md) — Master technical specification & phase plan
- [docs/DECISIONS.md](docs/DECISIONS.md) — Architecture Decision Records (ADRs) with empirical evidence
- [docs/timeline.md](docs/timeline.md) — Chronological engineering & debugging diary
- [docs/PROGRESS.md](docs/PROGRESS.md) — Live phase completion dashboard
- [docs/demo-script.md](docs/demo-script.md) — 5-minute live demo walkthrough & teardown plan
- [docs/report/report_draft.md](docs/report/report_draft.md) — Full 9-section CS471 final report draft

---

<div align="center">

Built by **Waleed Khalid** for **CS471 Cloud Computing** at **NUTECH Islamabad**.  
Licensed under the [MIT License](LICENSE).

</div>
