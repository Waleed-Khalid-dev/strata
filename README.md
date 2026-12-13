<div align="center">

<img src="assets/logo.png" alt="Strata Logo" width="112" />

# Strata

**Zero-idle autonomous AI agents on AWS Fargate.**

*Send plain-language tasks from Telegram. Strata launches an isolated ephemeral AWS Fargate sandbox with Playwright Chromium and Python, executes multi-step web workflows, publishes live HTTPS sites &amp; Excel reports, streams live progress, and shuts down to **$0.00/hr idle**.*

<p>
  <a href="https://github.com/Waleed-Khalid-dev/strata/actions/workflows/ci-cd.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/Waleed-Khalid-dev/strata/ci-cd.yml?style=flat-square&label=CI%2FCD&labelColor=09090B&logo=githubactions&logoColor=white" alt="CI/CD Status" />
  </a>
  <a href="https://github.com/Waleed-Khalid-dev/strata/actions/workflows/build-agent.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/Waleed-Khalid-dev/strata/build-agent.yml?style=flat-square&label=ECR%20Build&labelColor=09090B&logo=docker&logoColor=white" alt="ECR Agent Build" />
  </a>
  <img src="https://img.shields.io/badge/Python-3.12-18181B?style=flat-square&labelColor=09090B&logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/AWS%20CDK-v2%20%285%20Stacks%29-18181B?style=flat-square&labelColor=09090B&logo=amazonwebservices&logoColor=white" alt="AWS CDK v2" />
  <img src="https://img.shields.io/badge/ECS%20Fargate-%240%2Fhr%20Idle-18181B?style=flat-square&labelColor=09090B" alt="ECS Fargate" />
  <img src="https://img.shields.io/badge/Browser-Playwright-18181B?style=flat-square&labelColor=09090B&logo=playwright&logoColor=white" alt="Playwright" />
  <img src="https://img.shields.io/badge/LLM-Gemini%203.5%20Flash--Lite-18181B?style=flat-square&labelColor=09090B&logo=google&logoColor=white" alt="Gemini 3.5 Flash-Lite" />
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-18181B?style=flat-square&labelColor=09090B" alt="MIT License" />
  </a>
</p>

<p>
  <a href="#visual-showcase">Visual Showcase</a> &bull;
  <a href="#key-features">Features</a> &bull;
  <a href="#architecture">Architecture</a> &bull;
  <a href="#benchmarks--evaluation">Benchmarks</a> &bull;
  <a href="#getting-started">Quick Start</a> &bull;
  <a href="#deployment--cicd">Deployment</a> &bull;
  <a href="#roadmap">Roadmap</a> &bull;
  <a href="#documentation">Docs</a>
</p>

<br />

<img src="assets/social-card.png" alt="Strata — Zero-idle autonomous AI agents on AWS Fargate" width="100%" />

</div>

---

## Why Strata?

Standard chat assistants generate text and code snippets, then stop. Running real autonomous agents—ones that click through multi-page websites, execute Python scripts, generate formatted `.xlsx` workbooks, deploy live static sites, and run scheduled cloud monitors—normally requires keeping expensive EC2 instances or NAT Gateways running 24/7.

**Strata** eliminates idle compute entirely. Every task arriving through Telegram (`@Strataabot`) passes through a sub-second serverless ingress (API Gateway + Lambda + DynamoDB deduplication + SQS), enters an idempotent **AWS Step Functions (Standard)** workflow, and launches a fresh, single-task **AWS ECS Fargate** container (`1 vCPU / 2 GB`) in a public-only VPC (**0 NAT Gateways**). Inside that sandbox, a **Strands Agents** runtime powered by **Google Gemini 3.5 Flash-Lite** operates headless Playwright Chromium, Python, S3, and DynamoDB KV memory—streaming live step updates back to Telegram, sending real photos and file attachments, and exiting cleanly to `$0.00/hr` the second the job finishes.

---

## Visual Showcase

<table>
  <tr>
    <td width="50%" align="center">
      <img src="assets/screenshots/dashboard.png" alt="Strata Live Control Plane Dashboard" width="100%" />
      <br />
      <em><b>Strata Control Plane Dashboard</b> — Real-time task telemetry, success rate, Fargate spend, clickable artifacts, schedules &amp; KV state (<code>GET /dashboard</code>, $0/hr idle).</em>
    </td>
    <td width="50%" align="center">
      <img src="assets/screenshots/s2-live-site.png" alt="Autonomous NUTECH Cloud Club Website (S2)" width="100%" />
      <br />
      <em><b>Scenario S2 Output</b> — Dark-themed NUTECH Cloud Club site autonomously generated, uploaded to private S3, and served over HTTPS via <code>GET /sites/{task_id}/index.html</code>.</em>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="assets/screenshots/s1-checkout-proof.png" alt="Scenario S1 Autonomous Checkout Proof" width="100%" />
      <br />
      <em><b>Scenario S1 Proof Screenshot</b> — Captured autonomously inside Fargate Playwright Chromium after logging in, selecting the cheapest item, and completing checkout; delivered directly as a Telegram photo.</em>
    </td>
    <td width="50%" align="center">
      <img src="assets/screenshots/eval-charts.png" alt="Strata End-to-End Evaluation Charts" width="100%" />
      <br />
      <em><b>End-to-End Evaluation (S1–S4)</b> — 100% pass rate (12/12 live Step Functions runs), p50/p95 latency including Fargate cold start, and $0.00023–$0.00060 average compute cost per task.</em>
    </td>
  </tr>
</table>

<!--
Optional additional screenshots — drop your PNGs into assets/screenshots/ and uncomment this block:
<table>
  <tr>
    <td width="50%" align="center">
      <img src="assets/screenshots/telegram-demo.png" alt="Live Telegram Bot Walkthrough" width="100%" />
      <br />
      <em><b>Telegram Interface (@Strataabot)</b> — Live progress edits, clean HTML formatting, inline action buttons, proof screenshots &amp; Excel attachments.</em>
    </td>
    <td width="50%" align="center">
      <img src="assets/screenshots/step-functions-graph.png" alt="AWS Step Functions Execution Graph" width="100%" />
      <br />
      <em><b>AWS Step Functions (Standard)</b> — Live <code>MarkRunning &rarr; RunAgent (ecs:runTask.sync) &rarr; NotifySuccess &rarr; MarkDone</code> execution graph.</em>
    </td>
  </tr>
</table>
-->

---

## Key Features

### Autonomous Sandboxed Execution
- **Per-Task Ephemeral Fargate Containers:** Each job runs in a fresh `1 vCPU / 2 GB` Linux container (`agent/Dockerfile`) with Python 3.12, headless Playwright Chromium, `openpyxl`, and an isolated `/tmp/strata-work/<task_id>` workspace. Containers terminate immediately on exit (`0` idle compute).
- **Thread-Pinned Playwright Browser Engine:** All 8 browser tools (`open_url`, `page_text`, `extract_table`, `fill`, `click`, `press`, `wait_for`, `screenshot`) and teardown are pinned to a dedicated single-thread `ThreadPoolExecutor`, guaranteeing clean browser closure in `finally` with zero greenlet thread-affinity crashes.
- **Hard Guardrails:** Shared `TaskBudget` enforces a **25 tool-call cap** and **8-minute wall-clock limit** (`LIMIT REACHED` graceful stop), paired with Step Functions `600s` state timeouts and path-traversal protection across file and site tools.

### Rich Telegram Experience & Human Takeover
- **Live Step-by-Step Progress Edits:** As Fargate starts and calls tools, the container edits its initial Telegram status message live (`Launching sandbox` &rarr; `Step 1/25: Opening web page...` &rarr; `Finished in 16.8s | 14 tools | ~$0.0002`).
- **Clean HTML Formatting & Native Media:** Converts LLM Markdown to safe Telegram HTML (stripping malformed URL bold wrappers), attaches inline buttons (`Open Live Website`, `Download ...`, `Open Strata Dashboard`), uploads proof screenshots via `sendPhoto`, and sends `.xlsx`/`.csv` files directly via `sendDocument`.
- **Human-in-the-Loop Takeover (Stretch A):** Built-in `request_human_help(reason)` tool pauses the live browser session (`WAITING_HUMAN`), prompts the user in Telegram, and resumes seamlessly when the user responds with `/reply <input>`.

### Scheduling, Control Plane & Observability
- **Recurring Tasks with Persistent KV Memory:** `/schedule HH:MM <prompt>` registers an **Amazon EventBridge Scheduler** cron rule in `Asia/Karachi`, targeting `strata-tasks` SQS. Tasks compare state across runs using `kv_get` / `kv_set` (`strata-kv` DynamoDB table).
- **Live Web Control Plane (`GET /dashboard`):** Serverless dark-mode dashboard displaying task stats, live auto-refreshing history, clickable artifact links, active schedules, and KV memory at `$0/hr` idle.
- **Full CloudWatch Telemetry:** Emits CloudWatch Embedded Metric Format (EMF) custom metrics under namespace `Strata` (`TaskDuration`, `TaskSuccess`, `ToolCalls`, `TaskCostUSD`), visualized on `strata-dashboard` with SNS operational alarms (`strata-dlq-not-empty`, `strata-workflow-failed`, `strata-ingest-errors`).

### Telegram Commands Reference

| Command | Description |
|---|---|
| `<any plain-language task>` | Queues an autonomous Fargate agent task (atomic 30/day cap per chat) |
| `/start` / `/help` | Shows bot status and available commands |
| `/status` | Displays the latest task ID, status, and timestamp |
| `/dashboard` | Returns a clickable button to open the live Strata Control Plane Web Dashboard |
| `/schedule HH:MM <prompt>` | Creates a daily EventBridge Scheduler task (`Asia/Karachi`) |
| `/schedules` | Lists all active schedules for your chat |
| `/unschedule <id>` | Deletes an EventBridge schedule and its DynamoDB record |
| `/reply <text>` | Sends human input to resume a paused `WAITING_HUMAN` agent task |
| `/cost` | Reports today's UTC task count and estimated AWS Fargate spend |

---

## Architecture

### System Flow

```mermaid
flowchart TB
    User["User on Telegram (@Strataabot)"]
    GHA["GitHub Actions CI/CD\n(pytest + cdk synth + ECR Docker push)"]

    subgraph AWS["AWS Cloud (us-west-2) — 5 CDK Stacks ($0/hr Idle)"]
        subgraph API["StrataApiStack"]
            APIGW["API Gateway HTTP API\n(strata-http-api)"]
            Ingest["Lambda: strata-ingest\n(auth, dedupe, 30/day cap,\n/status /schedule /dashboard /reply /cost)"]
            Sites["Lambda: strata-sites\n(HTTPS proxy GET /sites/{proxy+})"]
            Dash["Lambda: strata-dashboard\n(GET /dashboard & /api/dashboard)"]
        end

        subgraph Core["StrataCoreStack"]
            SQS["SQS: strata-tasks\n(+ strata-tasks-dlq)"]
            DDB["DynamoDB (5 Tables)\nupdates · tasks · conversations\nschedules · kv"]
            S3["S3 Private Bucket\n(BLOCK_ALL, 7-day expiry\nartifacts/ & sites/)"]
            SM["Secrets Manager\n(strata/telegram, strata/llm)"]
            SSM["SSM Parameter Store\n(/strata/allowed_chat_ids)"]
            EBS["EventBridge Scheduler\n(Asia/Karachi cron)"]
        end

        subgraph Workflow["StrataWorkflowStack"]
            Starter["Lambda: strata-starter\n(batch=1, max_concurrency=3,\nidempotent StartExecution)"]
            SFN["Step Functions (Standard)\nstrata-task-workflow\nMarkRunning -> RunAgent -> Notify -> MarkDone\nCatch -> MarkFailed -> NotifyFailed"]
            Notify["Lambda: strata-notify\n(HTML, sendPhoto, sendDocument,\ninline buttons + CloudWatch EMF)"]
        end

        subgraph Compute["StrataComputeStack (0 NAT Gateways)"]
            ECR["ECR: strata-agent"]
            Fargate["Ephemeral ECS Fargate Task\n(1 vCPU / 2 GB, Public Subnet + Outbound SG)\nStrands + Playwright + openpyxl + Live Progress"]
        end

        subgraph Obs["StrataObsStack"]
            CW["CloudWatch Dashboard\n(strata-dashboard) & Alarms"]
            SNS["SNS Topic: strata-alerts"]
        end
    end

    Gemini["Google Gemini API\n(gemini-3.5-flash-lite)"]
    Web["Target Websites\n(saucedemo.com, books.toscrape.com)"]

    User -->|"POST /telegram"| APIGW
    User -->|"GET /sites/* & /dashboard"| APIGW
    APIGW --> Ingest
    APIGW --> Sites
    APIGW --> Dash
    Sites --> S3
    Dash --> DDB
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
    Fargate -->|"artifacts & sites"| S3
    Fargate -->|"answer, metrics, kv"| DDB
    Fargate -->|"live edits & /reply"| SM

    SFN --> Notify
    Notify --> DDB
    Notify --> SM
    Notify -->|"HTML + Photos + Files"| User
    Notify -->|"EMF Metrics"| CW
    CW --> SNS

    GHA -->|"docker push"| ECR
```

### Request Lifecycle & Double-Layer Idempotency

1. **Webhook Intake (`POST /telegram`):** `strata-ingest` verifies `X-Telegram-Bot-Api-Secret-Token` with constant-time `hmac.compare_digest`, checks `/strata/allowed_chat_ids` in SSM, and atomically claims `update_id` in `strata-updates` (`ConditionExpression="attribute_not_exists(update_id)"`, 24h TTL). Duplicate Telegram webhook retries return `200 {"ok": true, "duplicate": true}` without re-queuing.
2. **Rate Limiting & Queueing:** Atomic per-chat daily counter (`MAX_DAILY_TASKS=30`) guards spend before creating a `QUEUED` row in `strata-tasks`, sending the initial Telegram status message (capturing `status_message_id`), and pushing `{task_id, chat_id, text}` to `strata-tasks` SQS.
3. **Workflow Start:** `strata-starter` consumes SQS (`batch_size=1`, `max_concurrency=3`), loads recent conversation turns, and starts `strata-task-workflow` with `name=task_id`. Standard Step Functions enforces execution-name idempotency (`ExecutionAlreadyExists` is safely skipped).
4. **Ephemeral Sandbox Execution:** Step Functions sets status to `RUNNING` and invokes `ecs:runTask.sync` on `strata-agent-task` (`1 vCPU / 2 GB`, `assignPublicIp=ENABLED`). The container runs Strands + Playwright + Python tools, streams live status edits to Telegram, writes results/artifacts/metrics to DynamoDB & S3, and terminates cleanly.
5. **Delivery & Observability:** `strata-notify` formats the answer as Telegram HTML, attaches inline buttons, uploads screenshots/files directly to Telegram, edits the progress message with duration/tool/cost stats, records estimated cost on the task row, and emits CloudWatch EMF metrics. Any unhandled error routes through `Catch States.ALL -> MarkFailed -> NotifyFailed`.

### AWS CDK Stack Breakdown (`us-west-2`)

| Stack | Resources | Purpose |
|---|---|---|
| `StrataCoreStack` | 5 DynamoDB tables, SQS + DLQ, private S3 bucket (`BLOCK_ALL`, 7-day lifecycle), SSM parameter, Scheduler IAM role, Secrets Manager refs | Core state, durable queueing, artifact storage, and secrets isolation |
| `StrataApiStack` | HTTP API (`strata-http-api`), `strata-ingest`, `strata-sites`, `strata-dashboard` Lambdas | Telegram webhook, HTTPS private S3 site proxy, and live web control plane |
| `StrataComputeStack` | Public-only VPC (0 NAT Gateways), outbound-only SG, ECS Cluster, ECR repo, Fargate TaskDefinition (`1 vCPU / 2 GB`) | Zero-idle ephemeral container runtime |
| `StrataWorkflowStack` | Step Functions Standard state machine (`strata-task-workflow`), `strata-starter`, `strata-notify` Lambdas | Orchestration, retries/catch, Telegram delivery, and EMF metrics |
| `StrataObsStack` | CloudWatch Dashboard (`strata-dashboard`), 3 Alarms, SNS `strata-alerts` | Live telemetry and failure alerting |

### DynamoDB Data Model (`PAY_PER_REQUEST`)

| Table | Keys | Indexes / TTL | Purpose |
|---|---|---|---|
| `strata-updates` | PK: `update_id` (S) | TTL: `ttl` (24h) | Atomic Telegram webhook deduplication |
| `strata-tasks` | PK: `task_id` (S) | GSI: `chat-created-index` (`chat_id` + `created_at`) | Task lifecycle (`QUEUED`, `RUNNING`, `WAITING_HUMAN`, `AGENT_DONE`, `DONE`, `FAILED`), answer, artifacts, metrics, cost, daily counters |
| `strata-conversations` | PK: `chat_id` (S), SK: `ts` (S) | TTL: `ttl` (30d) | Rolling multi-turn conversation memory |
| `strata-schedules` | PK: `chat_id` (S), SK: `schedule_id` (S) | — | Active EventBridge Scheduler definitions (`Asia/Karachi`) |
| `strata-kv` | PK: `chat_id` (S), SK: `key` (S) | — | Persistent key-value memory across scheduled agent runs |

### Directory Structure

```text
Strata/
├── agent/                          # Ephemeral Fargate agent container
│   ├── Dockerfile                  # Python 3.12-slim + libatomic1 + Playwright Chromium + openpyxl
│   ├── main.py                     # Container entrypoint, Gemini model, live Telegram progress
│   ├── prompts.py                  # Agent system prompt & safety/formatting rules
│   ├── requirements.txt            # Agent runtime dependencies
│   └── tools/
│       ├── artifacts.py            # save_artifact (presigned S3) & publish_site (HTTPS /sites/)
│       ├── browser_tools.py        # Thread-pinned Playwright BrowserSession + 8 browser tools
│       ├── budget.py               # Shared 25-call / 480s wall-clock guard + progress hook
│       ├── code_tools.py           # Sandboxed write_file, read_file, list_files, run_python
│       ├── human.py                # Stretch A: request_human_help (/reply polling)
│       └── kv.py                   # Persistent DynamoDB kv_get / kv_set tools
├── services/                       # AWS Lambda microservices (Python 3.12)
│   ├── common/                     # Shared config, DynamoDB helpers, structured logging, Telegram HTML/media API
│   ├── ingest/                     # POST /telegram webhook + slash commands
│   ├── sites/                      # GET /sites/{proxy+} HTTPS private S3 proxy
│   ├── dashboard/                  # GET /dashboard & GET /api/dashboard live web control plane
│   ├── scheduler_cmds/             # /schedule, /schedules, /unschedule (EventBridge Scheduler)
│   ├── starter/                    # SQS -> idempotent Step Functions StartExecution
│   └── notify/                     # Step Functions -> Telegram HTML/photos/docs/buttons + EMF metrics
├── infra/                          # AWS CDK v2 (Python) IaC
│   ├── app.py                      # 5-stack CDK app entrypoint (us-west-2)
│   ├── costs.yaml                  # Reconciled Fargate & Gemini unit pricing table
│   └── stacks/                     # core_stack, api_stack, compute_stack, workflow_stack, obs_stack
├── eval/                           # Automated live evaluation harness & plotting
│   ├── scenarios.yaml              # S1–S4 prompts and deterministic verification assertions
│   ├── run_eval.py                 # Live Step Functions benchmark runner -> CSVs
│   ├── plot_results.py             # Generates eval_summary.md & eval_charts.png (matplotlib)
│   └── results/                    # Raw timestamped S1–S4 evaluation CSVs
├── tests/                          # Unit test suite (pytest, 20/20 passing)
├── scripts/                        # Operational utilities (set_webhook.py, gate checks)
├── assets/                         # Brand logo, GitHub social preview card & verified screenshots
├── docs/                           # Complete project documentation hub (see docs/INDEX.md)
│   ├── architecture.md             # Full architecture spec & Mermaid diagram
│   ├── DECISIONS.md                # Architecture Decision Records (ADRs) & AWS quota pivots
│   ├── PROGRESS.md                 # Live phase tracker
│   ├── ROADMAP.md                  # Master technical roadmap
│   ├── timeline.md                 # Chronological engineering diary
│   ├── demo-script.md              # <= 5 min live demo script & teardown runbook
│   └── report/                     # Final CS471 report draft, summary table & charts
└── .github/workflows/
    ├── ci-cd.yml                   # Automated pytest + cdk synth (+ optional cdk deploy)
    └── build-agent.yml             # Automated agent pytest + Docker build + Amazon ECR push
```

---

## Tech Stack

| Layer | Technology | Rationale |
|---|---|---|
| **Orchestration** | AWS Step Functions (Standard) + Amazon SQS (+ DLQ) | Visual execution graph, native `ecs:runTask.sync`, exact-once name idempotency, retry/catch resilience |
| **Compute Sandbox** | AWS ECS Fargate (`1 vCPU / 2 GB`, Public VPC) | Strong per-task container isolation with `$0.00/hr` idle cost and zero NAT Gateways |
| **Ingress & Web UI** | Amazon API Gateway HTTP API + AWS Lambda (Python 3.12) | Sub-second Telegram webhook acks, HTTPS private S3 site proxy, serverless Control Plane dashboard |
| **Agent & Browser** | Strands Agents SDK + Playwright Chromium + `openpyxl` | Structured tool calling, real DOM interaction, proof screenshots, and native `.xlsx` generation |
| **LLM Inference** | Google Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) | Fast, accurate multi-step tool calling behind a Secrets Manager-backed pluggable adapter |
| **State & Storage** | Amazon DynamoDB (`PAY_PER_REQUEST`) + Amazon S3 (`BLOCK_ALL`) | Serverless persistence with TTLs, atomic deduplication, and 7-day auto-expiring private artifacts |
| **Scheduling & Ops** | EventBridge Scheduler + CloudWatch EMF + SNS | Timezone-aware (`Asia/Karachi`) recurring tasks, custom metrics, dashboard, and operational alarms |
| **IaC & CI/CD** | AWS CDK v2 (Python) + GitHub Actions + Amazon ECR | Reproducible 5-stack infrastructure with automated `pytest`, `cdk synth`, and container pushes |

---

## Benchmarks & Evaluation

All four core scenarios were executed end-to-end through AWS Step Functions (`eval/run_eval.py`) against live external targets and validated with deterministic checks (checkout confirmation text, HTTP `200` site HTML verification, HTTP `200` `.xlsx` download check, and DynamoDB KV state):

| Scenario | Capability | Live Runs | Pass Rate | p50 E2E (s) | p95 E2E (s) | Avg Agent (s) | Avg Tool Calls | Avg Fargate Cost |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **S1** | Autonomous shopping on `saucedemo.com` (cheapest item: Sauce Labs Onesie) | 5 / 5 | **100%** | 91.81 | 97.38 | 20.94 | 14.0 | **$0.000287** |
| **S2** | Build & publish dark-themed static website over HTTPS `/sites/` | 1 / 1 | **100%** | 85.64 | 85.64 | 19.32 | 3.0 | **$0.000265** |
| **S3** | Scrape `books.toscrape.com` Travel, sort, build `.xlsx`, upload S3 | 5 / 5 | **100%** | 117.66 | 128.18 | 43.45 | 13.6 | **$0.000595** |
| **S4** | Scheduled `Asia/Karachi` price monitor + `strata-kv` memory | 1 / 1 (+1 live cron) | **100%** | 85.62 | 85.62 | 16.59 | 4.0 | **$0.000227** |

- **Cold-Start Breakdown:** End-to-end time (`85–129 s`) consists of ~`65–74 s` for on-demand Fargate provisioning + pulling the `686 MB` Chromium image from ECR, plus `16–54 s` of actual agent execution—the core trade-off for `$0.00/hr` idle cost.
- **Zero Orphaned Compute:** Every benchmark run verified `0` remaining `RUNNING` tasks in `strata-cluster`.
- **Decision Gate DG-5:** Custom Playwright tools + `gemini-3.5-flash-lite` achieved **100% (5/5 S1, 5/5 S3)**, surpassing the 70% bar without any scripted fallback.

---

## Real-World Cloud Engineering Pivots

Building on a real student AWS account uncovered four concrete quota/entitlement constraints. Rather than blocking, each was engineered around with zero loss in capability and documented in [docs/DECISIONS.md](docs/DECISIONS.md):

1. **Bedrock AgentCore (`0.0` quota, Support denied) &rarr; Ephemeral ECS Fargate (`ecs:runTask.sync`):** Preserved full per-task container isolation and `$0/hr` idle cost while gaining full control over `agent/Dockerfile`.
2. **Bedrock Nova (`0.0` quota) &rarr; Google Gemini 3.5 Flash-Lite (`strata/llm`):** Swapped the Strands model adapter via Secrets Manager while keeping 95% of the architecture on native AWS services.
3. **CloudFront (unverified-account block) &rarr; API Gateway `GET /sites/{proxy+}` (`strata-sites` Lambda):** Preserved HTTPS static site delivery and private S3 `BLOCK_ALL` at `$0` idle.
4. **CodeBuild (`0.0` concurrent builds) &rarr; GitHub Actions:** Automated `pytest`, `cdk synth`, and ECR Docker image pushes at `$0` CI cost.

---

## Getting Started

### Prerequisites

- **Python 3.12+**
- **Node.js 20+** and **AWS CDK CLI** (`npm install -g aws-cdk`)
- **AWS CLI v2** configured with a profile (default: `strata`, region: `us-west-2`)
- A **Telegram Bot Token** from `@BotFather`
- A **Google AI Studio API Key** for `gemini-3.5-flash-lite`

### 1. Clone & Set Up Local Environment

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

Expected: **`20 passed`** across `tests/test_agent_tools.py`, `tests/test_ingest.py`, `tests/test_sites.py`, and `tests/test_workflow_services.py`.

### 3. Configure Secrets in AWS Secrets Manager (`us-west-2`)

Never commit secrets to git. Create two JSON secrets in `us-west-2`:

| Secret Name | JSON Schema | Description |
|---|---|---|
| `strata/telegram` | `{"bot_token": "<BOTFATHER_TOKEN>", "webhook_secret": "<RANDOM_SECRET>"}` | Bot credentials and webhook header secret |
| `strata/llm` | `{"api_key": "<GEMINI_API_KEY>", "model_id": "gemini-3.5-flash-lite"}` | Google Gemini API key and model ID |

### 4. Bootstrap, Synthesize & Deploy All 5 CDK Stacks

```powershell
cd infra
cdk bootstrap --profile strata
cdk synth --profile strata
cdk deploy --all --require-approval never --profile strata
cd ..
```

### 5. Allowlist Your Chat & Register Telegram Webhook

```powershell
# Register webhook with Telegram using API Gateway output + strata/telegram secret
.venv\Scripts\python.exe scripts/set_webhook.py
```

Send `/start` to your bot—it replies with `Not authorized. Your chat id is <YOUR_CHAT_ID>`. Add your chat ID to SSM Parameter `/strata/allowed_chat_ids` (`us-west-2`), then send `/help` or `/dashboard`.

---

## Deployment & CI/CD

Strata uses two automated **GitHub Actions** workflows (configure `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in GitHub Repository Secrets):

| Workflow | Trigger | Actions |
|---|---|---|
| [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) | Every push / PR to `main`, plus `workflow_dispatch` | Runs `pytest -v` and `cdk synth --quiet` across all 5 stacks; optional manual `cdk deploy --all` |
| [`.github/workflows/build-agent.yml`](.github/workflows/build-agent.yml) | Push to `main` touching `agent/**`, plus `workflow_dispatch` | Runs unit tests, builds `agent/Dockerfile`, and pushes `:latest` and `:<short-sha>` to Amazon ECR (`us-west-2`) |

### Available Scripts & Commands

| Command | Purpose |
|---|---|
| `.venv\Scripts\python.exe -m pytest -v` | Run full 20-test unit suite |
| `cd infra && cdk synth --profile strata` | Validate all 5 CloudFormation templates |
| `cd infra && cdk deploy --all --profile strata` | Deploy or update all AWS stacks |
| `.venv\Scripts\python.exe scripts/set_webhook.py` | Bind Telegram webhook to `StrataApiStack` endpoint |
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

### Complete `$0.00` Teardown (Post-Grading)

```powershell
cd infra
cdk destroy --all --force --profile strata
```

Then delete retained secrets (`strata/telegram`, `strata/llm`) with `--force-delete-without-recovery`, delete ECR repo `strata-agent` if retained, and confirm `$0.00/day` in AWS Cost Explorer after 48 hours. See [docs/demo-script.md](docs/demo-script.md) for the exact step-by-step teardown commands.

---

## Troubleshooting

| Symptom | Root Cause | Fix |
|---|---|---|
| Telegram bot silent | Webhook URL/secret mismatch or chat ID not allowlisted | Run `scripts/set_webhook.py` and verify `/strata/allowed_chat_ids` in SSM |
| HTTP `429` in Fargate logs | Gemini free-tier `15 RPM` burst limit | Built-in exponential backoff in `agent/main.py`; pace batch evals with `--delay-sec 8` |
| `AccessDeniedException` on `strata/llm` | Task role missing Secrets Manager grant | Confirm `core.llm_secret.grant_read(self.task_def.task_role)` in `compute_stack.py` |
| `greenlet.error` on container exit | Playwright sync API closed from a different thread | Fixed in `agent/tools/browser_tools.py` via single-thread `ThreadPoolExecutor` |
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
- [x] **Phase 7:** CloudWatch EMF custom metrics, `strata-dashboard`, SNS alarms & `/cost`
- [x] **Phase 8:** GitHub Actions CI/CD (`pytest`, `cdk synth`, ECR Docker image builds)
- [x] **Phase 9:** Automated live evaluation harness, CSV logs & `matplotlib` charts
- [x] **Phase 10 (Stretch A + Polish):** Telegram HTML/photos/docs/buttons, live progress edits, `/reply` human takeover & live Control Plane Web Dashboard
- [x] **Phase 11:** Architecture diagram, CS471 report draft, 5-minute demo script & README showcase

---

## Documentation

All design records, engineering logs, and course deliverables live inside [`docs/`](docs/INDEX.md):

- [docs/COMPLETE_PROJECT_GUIDE.md](docs/COMPLETE_PROJECT_GUIDE.md) — **Master head-to-tail project bible & viva defense Q&A** (all 15 AWS services, secrets, lifecycles & pivots)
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
