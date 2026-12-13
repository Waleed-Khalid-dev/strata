# Strata — Complete Head-to-Tail Project Guide & Viva Defense Bible

> **Purpose of this document:** This is the single self-contained master reference for the entire **Strata** CS471 Cloud Computing project (NUTECH Islamabad, Waleed Khalid). You can read it directly before presentation/viva day, or upload this single file into any LLM and ask it to quiz you or explain any part of the system from head to tail.
> **Security note:** This file contains **zero secrets, zero API keys, zero bot tokens, and zero AWS Account IDs**.

---

## 1. Executive Pitch (30-Second Summary)

**Strata** is a zero-idle autonomous AI agent platform built on **AWS (`us-west-2`)** using Infrastructure-as-Code (**AWS CDK v2**, 5 stacks) and automated **GitHub Actions CI/CD**.

- A user sends plain-language goals to Telegram bot **`@Strataabot`** (e.g., buy the cheapest item on a shopping site, build and publish a dark-themed website over HTTPS, scrape a catalog into a sorted Excel `.xlsx` workbook, or schedule a daily price monitor).
- Instead of running expensive 24/7 EC2 servers or NAT Gateways (`~$32/month`), Strata queues each request serverlessly, orchestrates it with **AWS Step Functions (Standard)**, and launches a fresh, isolated, ephemeral **AWS ECS Fargate** container (`1 vCPU / 2 GB`) running **Strands Agents + Playwright Chromium + Python 3.12 + Google Gemini 3.5 Flash-Lite**.
- While running, the user can **watch the live cloud browser in real time** (`GET /live/{task_id}`), click **Take Over Browser** to click/type/scroll directly inside the cloud browser (for logins, CAPTCHAs, or signups), answer **proactive agent questions** (which automatically send a live screenshot to Telegram), or drop the task anytime via `/stop`.
- The moment the task finishes, the Fargate container exits cleanly to **`$0.00/hr` idle compute**, delivering clean Telegram HTML replies, inline action buttons, proof screenshots (`sendPhoto`), downloadable files (`sendDocument`), and CloudWatch EMF metrics.

---

## 2. Complete Inventory of Every AWS Service Used (What, Why & Where)

Every single resource in `us-west-2` is defined in Python AWS CDK under `infra/stacks/`:

| # | AWS Service | Plain English (What It Actually Is) | Exact Resource Name(s) | CDK Stack | How & Where We Used It (Exact Files & Steps) | Why We Chose It |
|---|---|---|---|---|---|---|
| 1 | **Amazon API Gateway (HTTP API v2)** | The **front door & receptionist** of our cloud backend. Gives us a secure `https://` web address and routes each URL path to the right Lambda. | `strata-http-api` | `StrataApiStack` | Defined in `infra/stacks/api_stack.py` (`apigwv2.HttpApi`). Routes `POST /telegram` -> `strata-ingest`, `GET /sites/{proxy+}` -> `strata-sites`, and `GET /dashboard`, `/api/dashboard`, `/live/{task_id}`, `/api/live/{task_id}/{state,frame,control}` -> `strata-dashboard`. Webhook bound via `scripts/set_webhook.py`. | ~70% cheaper & faster than REST API v1; built-in HTTPS without managing TLS certificates |
| 2 | **AWS Lambda (Python 3.12)** | **Tiny on-demand Python mini-servers** that wake up for milliseconds when called and sleep at `$0` when idle. | `strata-ingest`, `strata-sites`, `strata-dashboard`, `strata-starter`, `strata-notify` | `StrataApiStack` & `StrataWorkflowStack` | Implemented in `services/ingest/handler.py` (webhook/commands), `services/sites/handler.py` (private S3 HTML proxy), `services/dashboard/handler.py` (Control Plane + Live Browser API), `services/starter/handler.py` (SQS -> SFN), and `services/notify/handler.py` (Telegram HTML/media + EMF). Packaged via `Code.from_asset("services")`. | Scales to zero (`$0` idle), sub-second Telegram webhook acks (`< 300ms`) |
| 3 | **Amazon DynamoDB (`PAY_PER_REQUEST`)** | AWS's **fast cloud notebook / NoSQL database** storing key-value rows without running a DB server. | `strata-updates`, `strata-tasks` (+ GSI `chat-created-index`), `strata-conversations`, `strata-schedules`, `strata-kv` | `StrataCoreStack` | Created in `infra/stacks/core_stack.py`. Accessed via `services/common/ddb.py` (dedupe `attribute_not_exists(update_id)`, atomic 30/day counter, `/reply`, `/stop`, chat history), `agent/main.py` (writes answers/metrics/live browser state), and `agent/tools/kv.py` (`kv_get`/`kv_set`). | Serverless pay-per-request (`$0` idle), atomic conditional writes, native 24h/30d TTL expiry |
| 4 | **Amazon SQS (+ DLQ)** | A **reliable waiting line (ticket queue)** so incoming jobs never drop, plus a **DLQ quarantine box** for messages that fail 3 times. | `strata-tasks`, `strata-tasks-dlq` (`maxReceiveCount=3`) | `StrataCoreStack` | Created in `infra/stacks/core_stack.py`. `services/ingest/handler.py` and EventBridge Scheduler push `{task_id, chat_id, text}` here; `strata-starter` consumes with `SqsEventSource(batch_size=1, max_concurrency=3)` in `infra/stacks/workflow_stack.py`. Verified poison message landed in DLQ. | Decouples fast Telegram `200 OK` ack from slow Fargate work; zero lost tasks under spikes |
| 5 | **AWS Step Functions (Standard)** | A **visual flowchart / project manager** running steps in order, retrying transient glitches, and catching failures cleanly. | `strata-task-workflow` | `StrataWorkflowStack` | Defined in `infra/stacks/workflow_stack.py`: `MarkRunning` (DDB UpdateItem) -> `RunAgent` (`EcsRunTask` `ecs:runTask.sync`, 720s timeout, 2 ECS retries) -> `NotifySuccess` -> `MarkDone`, with `Catch States.ALL` -> `MarkFailed` -> `NotifyFailed`. Started by `services/starter/handler.py` with `name=task_id`. | Visual graph in Console, native `.sync` Fargate support, exact-once name idempotency, supports 5-min human takeover |
| 6 | **Amazon ECS Fargate** | A **disposable mini-computer in the cloud** (container) booted for 1 task only, then destroyed immediately when done. | Cluster `strata-cluster`, TaskDef `strata-agent-task` (`1 vCPU / 2 GB`) | `StrataComputeStack` | Defined in `infra/stacks/compute_stack.py`; triggered synchronously per task by Step Functions `RunAgent` with `assignPublicIp=ENABLED` and env overrides (`TASK_ID`, `CHAT_ID`, `PROMPT`, `HISTORY_JSON`). Runs `agent/main.py` and exits `0` (`0` tasks left running). | Full isolated Linux + Chromium sandbox without Lambda limits or `$30–$50/mo` idle EC2 servers |
| 7 | **Amazon ECR** | A **private cloud warehouse for Docker images** (packaged container snapshots). | `strata-agent` (`latest` + `<short-sha>`, max 3 images) | `StrataComputeStack` | Created in `infra/stacks/compute_stack.py` with lifecycle rule `max_image_count=3`. Built from `agent/Dockerfile` and pushed automatically by `.github/workflows/build-agent.yml` on every push to `agent/**`; pulled by Fargate on task start. | Fast in-region `us-west-2` pull; lifecycle rule keeps storage `< $0.07/month` |
| 8 | **Amazon VPC & Security Group** | Your **private virtual network + one-way firewall** (outbound internet allowed, all inbound traffic blocked). | `strata-vpc` (2 public subnets, **0 NAT Gateways**), `strata-agent-sg` | `StrataComputeStack` | Created in `infra/stacks/compute_stack.py` with `nat_gateways=0`, `SubnetType.PUBLIC`, and `allow_all_outbound=True` (zero inbound rules). Attached to every Fargate task in `workflow_stack.py` so containers reach Gemini, Telegram, S3, and target websites. | Saves `~$32/month` vs NAT Gateways while blocking all inbound internet access |
| 9 | **Amazon S3 (Private)** | AWS's **cloud hard drive** for storing websites, Excel files, screenshots, and live browser frames (`BLOCK_ALL` = completely private). | `strata-artifacts-<account>-us-west-2` (7-day expiry) | `StrataCoreStack` | Created in `infra/stacks/core_stack.py`. `agent/tools/artifacts.py` uploads `sites/{task_id}/*` & `artifacts/{task_id}/*` (24h presigned URLs); `agent/main.py` streams `live/{task_id}/frame.jpg`; `services/sites` reads `sites/*`; `services/dashboard` reads `live/*`. | Zero public bucket exposure; 7-day auto-expiry prevents storage creep |
| 10 | **AWS Secrets Manager** | An **encrypted digital vault** for sensitive tokens & API keys fetched securely at runtime. | `strata/telegram`, `strata/llm` | `StrataCoreStack` (imported refs) | Populated manually in AWS Console (`us-west-2`), imported by name in `core_stack.py`. Read at runtime by `services/common/config.py` (cached in Lambda) and `agent/main.py` (`_load_secret_json`) via `grant_read` IAM policies. | Zero secrets in git, CDK templates, or env vars |
| 11 | **AWS Systems Manager (SSM Parameter Store)** | A **cloud settings file** for non-secret config like allowed Telegram user IDs. | `/strata/allowed_chat_ids` | `StrataCoreStack` | Created in `infra/stacks/core_stack.py`, populated with our Telegram chat ID, read by `services/common/config.py` (`get_allowed_chat_ids`) inside `strata-ingest` to block unauthorized chats. | Free Standard tier; lets us add/remove users without redeploying code |
| 12 | **Amazon EventBridge Scheduler** | A **cloud alarm clock** that triggers recurring jobs at an exact Pakistan time every day. | Dynamic rules `strata-sched-<id>` (`Asia/Karachi`) + `strata-scheduler-role` | `StrataCoreStack` + `scheduler_cmds` | IAM role created in `core_stack.py`; schedules created/deleted dynamically via `boto3.client("scheduler")` in `services/scheduler_cmds/handler.py` when user runs `/schedule HH:MM <prompt>` or `/unschedule <id>`. Live-verified firing at `14:47 PKT`. | Native timezone-aware serverless cron at `$0` cost |
| 13 | **Amazon CloudWatch** | The **CCTV camera, logbook, graphs, and alarm watcher** for AWS. | Dashboard `strata-dashboard`, `/ecs/strata-agent`, `/aws/lambda/strata-*`, `Strata/*` EMF metrics, 3 Alarms | `StrataObsStack` | Dashboard & 3 alarms (`strata-dlq-not-empty`, `strata-workflow-failed`, `strata-ingest-errors`) defined in `infra/stacks/obs_stack.py`. Custom metrics (`TaskDuration`, `TaskSuccess`, `ToolCalls`, `TaskCostUSD`) emitted as EMF JSON from `services/notify/handler.py`. | Zero extra latency/cost for custom metrics via stdout EMF; unified live ops view |
| 14 | **Amazon SNS** | AWS's **emergency notification loudspeaker** that emails you when an alarm trips. | `strata-alerts` (confirmed email subscription) | `StrataObsStack` | Created in `infra/stacks/obs_stack.py` and attached as `SnsAction` on all 3 CloudWatch alarms; subscribed & confirmed via student email in AWS Console. | Immediate email alert if DLQ gets poison messages or Step Functions fails |
| 15 | **AWS IAM** | The **security guard & keycard system** controlling which service can touch which resource. | Per-Lambda roles, Fargate `TaskRole` & `ExecutionRole`, `strata-scheduler-role` | All Stacks | Scoped via CDK `grant_read`, `grant_read_write_data`, `grant_send_messages` in every stack (e.g., `core.artifacts_bucket.grant_read(self.sites_fn, "sites/*")`, `grant_read(self.dashboard_fn, "live/*")`). | Enforces least-privilege access across all 5 stacks |

### External Services
- **Google Gemini API (`gemini-3.5-flash-lite`):** The **AI brain** — invoked inside `agent/main.py` via `strands.models.gemini.GeminiModel` using `api_key` from `strata/llm` with 4-attempt exponential backoff on HTTP `429`.
- **Telegram Bot API (`@Strataabot`):** The **remote control UI** — receives webhooks in `services/ingest/handler.py` and sends HTML replies, inline buttons, live edits, photos (`sendPhoto`), and `.xlsx` attachments (`sendDocument`) via `services/common/telegram.py` & `agent/tools/human.py`.
- **GitHub Actions:** The **automated builder/tester** — `.github/workflows/ci-cd.yml` runs `pytest` + `cdk synth` on every push/PR; `.github/workflows/build-agent.yml` builds `agent/Dockerfile` and pushes to ECR `us-west-2`.

---

## 2B. Complete Tech Stack Breakdown (Step-by-Step)

| Layer / Pipeline Step | Technology & Version | Plain English (What It Actually Is) | How & Where We Used It in Strata | Why Chosen Over Alternatives |
|---|---|---|---|---|
| **1. User Interface** | Telegram Bot API (`@Strataabot`) + Web Control Plane (HTML/CSS/JS) | The **chat app & web screen** the user actually sees and clicks — no mobile app to install. | `services/common/telegram.py` formats Markdown -> Telegram HTML, buttons, photos & docs; `services/dashboard/handler.py` serves dark-mode `/dashboard` & `/live/{task_id}` browser takeover UI. | Zero app install, instant HTTPS webhooks, built-in media & button support |
| **2. API Edge & Routing** | Amazon API Gateway HTTP API (v2) | The **front door / traffic router** giving us one secure `https://` URL that forwards each route to the right Lambda. | Configured in `infra/stacks/api_stack.py` (`strata-http-api`) routing `/telegram`, `/sites/{proxy+}`, `/dashboard`, `/live/{task_id}`, and `/api/live/*`. | 70% cheaper than REST API v1, automatic TLS certificate, `$0` idle |
| **3. Serverless Compute (Glue)** | AWS Lambda (`Python 3.12`) | **Instant mini-functions in the cloud** that run small Python handlers and shut off immediately (`$0` idle). | 5 handlers under `services/` (`ingest`, `sites`, `dashboard`, `starter`, `notify`), unit-tested in `tests/test_ingest.py`, `test_sites.py`, `test_workflow_services.py`. | Sub-second Telegram webhook acks; scales cleanly to zero |
| **4. Messaging & Buffering** | Amazon SQS + Dead-Letter Queue (`maxReceiveCount=3`) | A **safe waiting queue** so incoming requests never drop under load, plus a quarantine box (DLQ) for failed messages. | Created in `infra/stacks/core_stack.py`; enqueued by `services/ingest` & EventBridge Scheduler; consumed by `services/starter` (`batch_size=1, max_concurrency=3`). | Decouples webhook ack from slow container launches; isolates poison messages |
| **5. Workflow Orchestration** | AWS Step Functions (**Standard**) | A **cloud conductor / state machine** tracking each task step-by-step, retrying glitches, and catching failures. | Defined in `infra/stacks/workflow_stack.py` (`MarkRunning -> RunAgent -> NotifySuccess -> MarkDone`, `Catch -> MarkFailed -> NotifyFailed`, 720s timeout); triggered with `name=task_id` for idempotency. | Native `ecs:runTask.sync`, exact-once name idempotency, supports 5-min human takeover, visual Console graph |
| **6. Ephemeral Sandbox** | AWS ECS Fargate (`1 vCPU / 2 GB`, Public VPC, **0 NAT Gateways**) | A **throwaway cloud computer** booted for 1 task only and destroyed on exit (`$0/hr` idle). | Defined in `infra/stacks/compute_stack.py` (`strata-cluster`, `strata-agent-task`); launched synchronously per task by Step Functions `RunAgent` and verified `0` running tasks after every run. | Avoids Lambda's 250 MB/browser limits and EC2/NAT's `$32–$50/mo` idle cost |
| **7. Container & Runtime** | Docker (`python:3.12-slim`) + Amazon ECR | A **sealed software box** bundling Python + Chrome + libraries, stored in AWS's private container warehouse. | `agent/Dockerfile` installs `libatomic1`, `agent/requirements.txt`, and `playwright install --with-deps chromium` (`~686 MB`); built & pushed to ECR by `.github/workflows/build-agent.yml`. | Identical reproducible container pulled fast in-region by Fargate |
| **8. AI Agent Framework** | Strands Agents SDK (`strands-agents[gemini] 1.69+`) | The **loop manager** connecting the AI brain to Python tools so it can browse, code, save files, and ask humans. | Wired in `agent/main.py` (`Agent(model=model, system_prompt=SYSTEM_PROMPT, tools=tools)`) with 15 `@tool` functions wrapped by `TaskBudget` (`agent/tools/budget.py`). | Clean Python `@tool` API, built-in token usage metrics, pluggable Bedrock/Gemini models |
| **9. LLM Inference** | Google Gemini 3.5 Flash-Lite (`gemini-3.5-flash-lite`) | The **AI brain** that reads prompts & web pages, writes code, and decides which tool to run next. | Configured via `GeminiModel(temperature=0.0, max_output_tokens=16384)` in `agent/main.py` using key from `strata/llm`, wrapped in `_run_with_backoff` for HTTP 429 retries. | Fast, accurate tool calling within free tier (15 RPM / 500 RPD) after AWS Bedrock quota denial |
| **10. Browser Automation** | Playwright (`sync_api`, headless Chromium) + `ThreadPoolExecutor(max_workers=1)` | A **remote-controlled invisible Chrome browser** driven by Python — clicks, types, scrolls, and streams live screenshots. | `agent/tools/browser_tools.py` pins all Playwright ops & teardown to one worker thread; streams `live/{task_id}/frame.jpg` after every action; executes human `(x,y)` clicks/typing during takeover. | Reliable DOM locators; single-thread executor eliminates greenlet shutdown crashes |
| **11. Data & File Synthesis** | `openpyxl 3.1.5` + Python `subprocess` | A **Python library that builds real Excel `.xlsx` files** and runs generated scripts safely in `/tmp`. | `agent/tools/code_tools.py` runs isolated scripts in `/tmp/strata-work/<task_id>` with `_safe_path` traversal protection; used in Scenario S3 to sort scraped books and build `.xlsx` files. | Native Excel generation without heavy office suites |
| **12. Persistence & State** | Amazon DynamoDB (`PAY_PER_REQUEST`, 5 tables) + Amazon S3 (`BLOCK_ALL`, 7-day TTL) | **Cloud database tables** (for statuses, history, KV, schedules) + **private cloud file storage** (for sites, `.xlsx`, screenshots, live frames). | Provisioned in `infra/stacks/core_stack.py`; accessed across `services/common/ddb.py`, `agent/tools/artifacts.py`, `agent/tools/kv.py`, `services/sites`, and `services/dashboard`. | Zero idle billing, atomic conditional writes, automatic TTL expiry |
| **13. Scheduling** | Amazon EventBridge Scheduler (`Asia/Karachi`) | A **cloud alarm clock** waking Strata up daily at a chosen Pakistan time. | Managed by `services/scheduler_cmds/handler.py` (`/schedule`, `/schedules`, `/unschedule`) targeting `strata-tasks` SQS using `strata-scheduler-role`; verified live at `14:47 PKT`. | Native timezone-aware serverless cron at `$0` |
| **14. Observability & Alerts** | Amazon CloudWatch (Logs, EMF Metrics, Dashboard, Alarms) + Amazon SNS | **Health monitoring, live graphs, and email alarms** showing latency/cost and emailing on errors. | Provisioned in `infra/stacks/obs_stack.py`; EMF metrics emitted by `services/notify/handler.py`; `/cost` aggregates daily spend from DynamoDB; SNS email confirmed by student. | Zero-overhead custom metrics via stdout EMF + automated incident alerts |
| **15. IaC, Testing & CI/CD** | AWS CDK v2 (Python), `pytest 9.2`, GitHub Actions, `matplotlib` | **Infrastructure-as-Code** (all AWS resources defined as Python code) + automated tests, builds & benchmark charts. | 5 CDK stacks in `infra/stacks/`, 22 tests in `tests/`, workflows in `.github/workflows/{ci-cd,build-agent}.yml`, live harness in `eval/run_eval.py` & charts via `eval/plot_results.py`. | Full reproducible cloud rebuild (`cdk destroy` + `cdk deploy`) at `$0` CI cost |

---

## 2C. AWS CDK Stack Breakdown (5 Stacks & Dependency Order)

Deployment dependency graph (`infra/app.py`, region `us-west-2`, tagged `Project=Strata`, `Course=CS471`):

```text
StrataCoreStack
   ├──► StrataApiStack
   │       ├──► StrataComputeStack
   │       │       └──► StrataWorkflowStack ──► StrataObsStack
   │       └──────────────► (dashboard_url) ──────┘
   └──────────────────────────────────────────────► StrataObsStack
```

1. **`StrataCoreStack` (`infra/stacks/core_stack.py`) — Stateful Foundation (Zero Compute)**
   - **Resources:** 5 DynamoDB tables (`strata-updates`, `strata-tasks` + `chat-created-index` GSI, `strata-conversations`, `strata-schedules`, `strata-kv`), SQS `strata-tasks` + `strata-tasks-dlq`, Private S3 bucket (`BLOCK_ALL`, 7-day lifecycle), SSM parameter `/strata/allowed_chat_ids`, IAM role `strata-scheduler-role` (`sqs:SendMessage`), imported Secrets Manager refs (`strata/telegram`, `strata/llm`).
   - **Why separate:** Isolates stateful data/queues so API, compute, or workflow stacks can be updated without risking data tables.
2. **`StrataApiStack` (`infra/stacks/api_stack.py`) — Edge Ingress, Site Proxy & Live Web UI**
   - **Resources:** HTTP API `strata-http-api`, `strata-ingest` Lambda (`POST /telegram`), `strata-sites` Lambda (`GET /sites/{proxy+}`, read-only `sites/*`), `strata-dashboard` Lambda (`GET /dashboard`, `GET /api/dashboard`, `GET /live/{task_id}`, `GET /api/live/{task_id}/{state,frame}`, `POST /api/live/{task_id}/control`, read-only `live/*` + read-write `strata-tasks`).
   - **Exports:** `ApiUrl`, `SiteBaseUrl`, `DashboardUrl`.
3. **`StrataComputeStack` (`infra/stacks/compute_stack.py`) — Zero-Idle Ephemeral Sandbox**
   - **Resources:** Public-only VPC `strata-vpc` (2 AZs, **0 NAT Gateways**), outbound-only SG `strata-agent-sg`, ECS Cluster `strata-cluster`, ECR repository `strata-agent` (max 3 images), LogGroup `/ecs/strata-agent` (7-day retention), Fargate TaskDefinition `strata-agent-task` (`1 vCPU / 2 GB`, `strata-agent:latest`), TaskRole grants (`artifacts_bucket`, `tasks_table`, `kv_table`, `strata/llm`, `strata/telegram`).
4. **`StrataWorkflowStack` (`infra/stacks/workflow_stack.py`) — Durable Orchestration**
   - **Resources:** Standard Step Functions `strata-task-workflow` (`MarkRunning` -> `RunAgent` `ecs:runTask.sync` `720s` timeout + 2 transient retries -> `NotifySuccess` -> `MarkDone`, `Catch States.ALL` -> `MarkFailed` -> `NotifyFailed`), `strata-starter` Lambda (`SqsEventSource`, `batch_size=1`, `max_concurrency=3`), `strata-notify` Lambda (`DASHBOARD_URL` wired for inline buttons + EMF logs).
5. **`StrataObsStack` (`infra/stacks/obs_stack.py`) — Monitoring & Alerting**
   - **Resources:** SNS Topic `strata-alerts` (confirmed email subscription), CloudWatch Dashboard `strata-dashboard` (SQS depth/age, SFN started/succeeded/failed, Lambda errors/duration, custom `Strata/*` EMF metrics), and 3 CloudWatch Alarms (`strata-dlq-not-empty`, `strata-workflow-failed`, `strata-ingest-errors`) wired to SNS.

---

## 3. Secrets, Credentials & Security Hygiene

| Credential / Config | Where It Lives | Schema / Format | Who Can Read It | Never Stored In |
|---|---|---|---|---|
| Telegram Bot Token & Webhook Secret | AWS Secrets Manager `strata/telegram` (`us-west-2`) | `{"bot_token": "...", "webhook_secret": "..."}` | `strata-ingest`, `strata-notify`, Fargate `TaskRole` | Git, `.env`, CDK code, logs |
| Gemini API Key & Model | AWS Secrets Manager `strata/llm` (`us-west-2`) | `{"api_key": "...", "model_id": "gemini-3.5-flash-lite"}` | Fargate `TaskRole` | Git, `.env`, CDK code, logs |
| Authorized Telegram Users | SSM `/strata/allowed_chat_ids` (`us-west-2`) | Comma-separated chat IDs | `strata-ingest` | Hardcoded source |
| GitHub Actions AWS Deploy Keys | GitHub Repository Secrets (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`) | IAM credentials for `strata-dev` | GitHub Actions runners | Git repo |

**Built-in Security Controls:**
1. **Webhook Signature Verification:** `strata-ingest` rejects any request missing or mismatching `X-Telegram-Bot-Api-Secret-Token` with HTTP `403` using constant-time `hmac.compare_digest`.
2. **Allowlist Gate:** Unauthorized Telegram chats receive `"Not authorized. Your chat id is <id>"` and cannot queue any task or spend credits.
3. **Daily Spend Cap:** Atomic DynamoDB counter enforces max `30` tasks/day per chat (`MAX_DAILY_TASKS=30`).
4. **Concurrency Guard:** `strata-starter` SQS trigger enforces `batch_size=1`, `max_concurrency=3` (fits safely under account Lambda concurrency quota of `10` and Fargate `8.0` vCPU quota).
5. **Path-Traversal Protection:** Both `agent/tools/code_tools.py` (`_safe_path`) and `services/sites/handler.py` reject `..` and absolute paths outside `/tmp/strata-work/<task_id>` or `sites/`.
6. **Hard Agent Budgets:** `TaskBudget` caps every task at **35 tool calls** and **540s (9 min)** wall-clock; Step Functions enforces a hard **720s (12 min)** timeout.

---

## 4. End-to-End Request Lifecycles (Step-by-Step)

### A. Normal Autonomous Task (S1 Shopping, S2 Web App, S3 Excel)
1. User sends a message to `@Strataabot`.
2. Telegram POSTs update JSON to `API Gateway -> strata-ingest`.
3. `strata-ingest` checks webhook secret (`403` if invalid) -> allowlist -> atomic `claim_update_id` in `strata-updates` (`duplicate: true` if Telegram retried) -> atomic daily cap -> sends Telegram `"Strata queued task..."` with clickable **`[ Watch Live Browser ]`** button (saving `status_message_id`) -> writes `QUEUED` row to `strata-tasks` -> enqueues message on `strata-tasks` SQS -> returns HTTP `200` in `< 300ms`.
4. `strata-starter` pulls 1 SQS message -> loads last 6 turns from `strata-conversations` -> calls `sfn.start_execution(name=task_id, ...)` on `strata-task-workflow`. If SQS redelivered a duplicate, `ExecutionAlreadyExists` is caught and ignored (`duplicates: 1`).
5. Step Functions runs:
   - `MarkRunning`: sets `strata-tasks.status = RUNNING`.
   - `RunAgent`: launches ephemeral Fargate task (`ecs:runTask.sync`) passing `TASK_ID`, `CHAT_ID`, `PROMPT`, `HISTORY_JSON`.
6. Inside Fargate (`agent/main.py`):
   - Fetches Gemini key & Telegram token from Secrets Manager.
   - Edits Telegram status message live on container start and every tool call (`Step 4/35: Filling form input...`).
   - Runs Strands Agent with 15 tools: `write_file`, `read_file`, `list_files`, `run_python`, `save_artifact`, `publish_site`, `open_url`, `page_text`, `click`, `fill`, `press`, `wait_for`, `extract_table`, `screenshot`, `kv_get`, `kv_set`, `request_human_help`.
   - Every Playwright action captures a fast `65%` JPEG viewport frame -> uploads to `s3://.../live/{task_id}/frame.jpg` and logs step to `strata-tasks`.
   - Writes final `answer`, `artifacts`, `metrics` (`duration_s`, `tool_calls`, tokens) to `strata-tasks` (`status = AGENT_DONE`).
   - Closes Chromium cleanly on its dedicated worker thread in `finally`, deletes `/tmp/strata-work/<task_id>`, and exits with code `0` -> Fargate destroys the container immediately.
7. Step Functions runs `NotifySuccess` (`strata-notify`):
   - Computes Fargate cost (`duration_s * $0.00001371`), updates `strata-tasks.estimated_cost_usd`, appends turn to `strata-conversations`.
   - Converts LLM Markdown to safe Telegram HTML (`markdown_to_telegram_html`, stripping `**` around bare URLs).
   - Edits live progress message to completion summary (`Finished in 16.8s (14 tools, ~$0.0002)`).
   - Sends formatted answer + inline buttons (`Open Live Website`, `Download ...`, `Open Strata Dashboard`).
   - Downloads screenshot/file artifacts from presigned URLs and pushes them directly into chat via `sendPhoto` (proof screenshots) and `sendDocument` (`.xlsx` workbooks).
   - Prints CloudWatch EMF JSON (`Strata/TaskDuration`, `TaskSuccess`, `ToolCalls`, `TaskCostUSD`).
8. Step Functions runs `MarkDone` -> `strata-tasks.status = DONE`.

### B. Muse-Style Live Browser Viewer & Interactive Takeover (`GET /live/{task_id}`)
- **Watching Live:** Opening `GET /live/{task_id}` (via Telegram's `Watch Live Browser` button, `/live`, or `/dashboard`) polls `GET /api/live/{task_id}/state` every `900ms`. When `live_frame_ts` advances, it double-buffers and swaps `GET /api/live/{task_id}/frame` (served from private S3 `live/{task_id}/frame.jpg`) with zero flicker.
- **Manual Takeover Mid-Task:** Clicking **Take Over Browser** sends `POST /api/live/{task_id}/control` (`{mode: "takeover"}`), setting `control_mode = "HUMAN"` in DynamoDB. Before its next tool call, `agent/main.py` detects `control_mode == "HUMAN"` and enters `process_human_takeover_loop`.
- **Direct Control:** Clicking on the viewport maps the click to exact `(x, y)` in `1280x900` and queues `{action: "click", x, y}` (or `type`, `press`, `scroll`, `goto`, `back`) in `strata-tasks.human_actions`. The Fargate container executes each action directly on the live Playwright page within `~0.9s` and uploads a fresh JPEG frame!
- **Handing Back:** Clicking **Hand Back to Agent** sets `control_mode = "AGENT"`. Strata calls `page_text()` to inspect the new page state (e.g., logged-in dashboard) and seamlessly finishes the goal without restarting the browser!
- **Dropping a Task (`/stop`):** Sending `/stop` in Telegram or clicking **Drop Task** sets `cancel_requested = True` -> `TaskBudget` raises `TaskCancelled` -> container writes `"Task dropped by user."` and shuts down cleanly (`exitCode=0`).

### C. Proactive Human Decisions with Auto-Screenshot (`request_human_help`)
- If Strata hits a tie/ambiguity (e.g., two `$15.99` shirts in different colors) or a login/OTP/CAPTCHA, it calls `request_human_help(reason)`:
  1. Captures a PNG of the live browser page and sends it **directly as a photo in Telegram**.
  2. Sets `status = WAITING_HUMAN`, `control_mode = HUMAN`, `human_question = reason`.
  3. Sends a Telegram prompt with a **`[ Watch & Take Over Live Browser ]`** button and waits up to 5 minutes (`300s`).
  4. User replies via `/reply <choice>` in Telegram OR answers/takes over inside the Live Browser Viewer -> Strata resumes with the human's decision!

### D. Scheduled Task (S4 — EventBridge Scheduler + KV Memory)
1. User sends `/schedule 08:00 Open https://books.toscrape.com, find the price of "A Light in the Attic", compare with kv key light_price...`.
2. `strata-ingest` -> `scheduler_cmds` creates an EventBridge Scheduler cron (`cron(0 8 * * ? *)`, `ScheduleExpressionTimezone="Asia/Karachi"`) targeting `strata-tasks` SQS and stores metadata in `strata-schedules`.
3. At 08:00 PKT, EventBridge enqueues `{chat_id, text, scheduled: true}` into SQS -> `strata-starter` generates `task_id = sched-<uuid>` and launches Step Functions -> Fargate reads/updates `strata-kv` (`light_price`) and notifies Telegram.
4. `/schedules` lists active rules; `/unschedule <id>` deletes both the EventBridge schedule and DynamoDB row.

### E. Failure, Retry, DLQ & SNS Alerting Lifecycle
1. **Transient ECS/Network Glitch:** Step Functions `RunAgent` automatically retries up to `2` times (`interval=5s`, `backoff_rate=2.0`) on `ECS.AmazonECSException` / `ECS.ServerException`.
2. **Container Error or 720s Timeout:** `Catch States.ALL` transitions to `MarkFailed` (`strata-tasks.status = FAILED`) -> invokes `NotifyFailed` (`strata-notify` edits the live status message to failed, sends a clean Telegram apology with `task_id`, and emits `TaskSuccess=0` EMF metric).
3. **Poison SQS Message:** If `strata-starter` fails to process an SQS message 3 times (`maxReceiveCount=3`), SQS automatically moves it to `strata-tasks-dlq`.
4. **Automated Alerting:** CloudWatch alarms (`strata-dlq-not-empty`, `strata-workflow-failed`, `strata-ingest-errors`) transition to `ALARM` and immediately email the admin via SNS topic `strata-alerts`.

### F. Visual End-to-End Timeline (Single Task from `t=0s` to `$0/hr` Idle)
```text
t = 0.0s   Telegram POST /telegram ─► API Gateway ─► strata-ingest (HMAC + allowlist + dedupe + 30/day cap)
t = 0.3s   strata-ingest replies "Queued + [Watch Live Browser]", writes DynamoDB QUEUED, pushes SQS, returns 200 OK
t = 0.8s   SQS triggers strata-starter (max_concurrency=3) ─► Step Functions StartExecution(name=task_id)
t = 1.2s   SFN MarkRunning (DynamoDB RUNNING) ─► SFN RunAgent (ecs:runTask.sync) requests 1 vCPU/2 GB Fargate task
t = 1–68s  AWS provisions Fargate ENI (assignPublicIp=ENABLED) and pulls strata-agent:latest (686 MB) from ECR
t = 68s    agent/main.py boots, reads Secrets Manager (strata/llm, strata/telegram), edits Telegram -> "Sandbox ready"
t = 69–92s Strands + Gemini 3.5 Flash-Lite executes Playwright/Python/S3/KV tools:
             • every browser action uploads live/{task_id}/frame.jpg to S3 (viewable live at /live/{task_id})
             • before every tool call checks DynamoDB for Take Over (control_mode=HUMAN) or /stop (cancel_requested)
             • on ambiguity/login calls request_human_help -> sends Telegram photo + pauses up to 5 min for /reply or Take Over
t = 92s    Agent writes answer, artifacts, metrics to DynamoDB (AGENT_DONE), closes Chromium in finally, deletes /tmp, exits 0
t = 93s    Fargate destroys container ($0.00/hr idle resumed)
t = 94s    SFN NotifySuccess ─► strata-notify computes cost, sends Telegram HTML + buttons + sendPhoto/sendDocument + EMF metrics
t = 95s    SFN MarkDone (DynamoDB DONE) ─► Execution SUCCEEDED
```

---

## 5. Complete Codebase Map

- **`agent/` (Dockerized Fargate Sandbox)**
  - `Dockerfile`: `public.ecr.aws/docker/library/python:3.12-slim` + `libatomic1` + `playwright install --with-deps chromium` + `requirements.txt` (`strands-agents[gemini]`, `playwright`, `openpyxl`, `boto3`).
  - `main.py`: Entrypoint, Secrets loading, `_LiveProgress` (Telegram live edits), `_LiveStreamer` (S3 JPEG streaming + DynamoDB log), `_before_tool` (takeover/cancel check), Gemini 429 exponential backoff.
  - `prompts.py`: Agent instructions emphasizing persistence, proof screenshots, plain URLs, and proactive `request_human_help`.
  - `tools/browser_tools.py`: `BrowserSession` pinned to a single `ThreadPoolExecutor(max_workers=1)` (prevents greenlet thread crashes), 8 generic tools + `capture_jpeg_bytes`, `capture_png_bytes`, `execute_human_action`.
  - `tools/budget.py`: Thread-safe `TaskBudget` (35 calls / 540s) + `TaskCancelled`.
  - `tools/human.py`: `request_human_help` + `process_human_takeover_loop`.
  - `tools/code_tools.py`: Sandboxed `write_file`, `read_file`, `list_files`, `run_python`.
  - `tools/artifacts.py`: `save_artifact` (24h S3 presigned URL) & `publish_site` (uploads directory under `sites/{task_id}/`).
  - `tools/kv.py`: `kv_get` / `kv_set` against `strata-kv`.
- **`services/` (Serverless Lambdas)**
  - `common/{config,ddb,logging,telegram}.py`: Shared SSM/Secrets caching, DynamoDB helpers, JSON logging, and full Telegram API (`markdown_to_telegram_html`, `send_message`, `edit_message`, `send_photo`, `send_document`).
  - `ingest/handler.py`: `POST /telegram` webhook + `/start`, `/help`, `/live`, `/stop`, `/status`, `/dashboard`, `/reply`, `/schedule`, `/schedules`, `/unschedule`, `/cost`.
  - `sites/handler.py`: `GET /sites/{proxy+}` private S3 HTTPS proxy.
  - `dashboard/handler.py`: `GET /dashboard`, `GET /api/dashboard`, `GET /live/{task_id}`, `GET /api/live/{task_id}/{state,frame}`, `POST /api/live/{task_id}/control`.
  - `scheduler_cmds/handler.py`: EventBridge Scheduler CRUD (`Asia/Karachi`).
  - `starter/handler.py`: SQS -> idempotent `StartExecution(name=task_id)`.
  - `notify/handler.py`: Telegram HTML/photo/doc/button delivery + cost recording + CloudWatch EMF.
- **`infra/` (AWS CDK v2)**
  - `app.py` + `stacks/{core_stack,api_stack,compute_stack,workflow_stack,obs_stack}.py` + `costs.yaml`.
- **`eval/` & `tests/` & `.github/workflows/`**
  - `eval/{scenarios.yaml,run_eval.py,plot_results.py}` + `eval/results/*.csv`
  - `tests/` (`22/22` unit tests passing via `pytest`)
  - `.github/workflows/{ci-cd.yml,build-agent.yml}`

---

## 6. Every Engineering Challenge We Faced & How We Solved It

| # | Challenge / Error | Root Cause | Solution Implemented |
|---|---|---|---|
| 1 | `uv pip install` hung on PyPI | Windows host IPv6 route to PyPI timed out | Built `.venv` with CPython 3.12 `python -m venv` + `pip` |
| 2 | Bedrock & AgentCore quotas `0.0` (Dec 9 AWS Support denial) | New/upgraded student account blocked on Bedrock & AgentCore | Pivoted to `us-west-2` ephemeral **ECS Fargate (`ecs:runTask.sync`)** + **Google Gemini 3.5 Flash-Lite** (`strata/llm`) |
| 3 | CloudFront `CREATE_FAILED` (`account must be verified`) | Account entitlement block on CloudFront | Replaced CloudFront with HTTPS API Gateway `GET /sites/{proxy+}` -> `strata-sites` Lambda reading private S3 `sites/*` |
| 4 | AWS CodeBuild quota `0.0` concurrent builds | Account limit on CodeBuild | Replaced CodeBuild with free **GitHub Actions** (`build-agent.yml` + `ci-cd.yml`) pushing directly to ECR `us-west-2` |
| 5 | Lambda `ConcurrentExecutions` limit = `10` | AWS requires >=10 unreserved concurrency | Enforced concurrency via `SqsEventSource(max_concurrency=3)` + DynamoDB 30/day cap instead of reserved concurrency |
| 6 | Playwright Node driver failed (`libatomic.so.1` missing) | Minimal `python:3.12-slim` lacked `libatomic1` | Added `apt-get install -y libatomic1` in `agent/Dockerfile` |
| 7 | `MaxTokensReachedException` on S2 HTML generation | Default 4096 output tokens too tight for rich HTML/CSS | Raised `max_output_tokens` to `16384` |
| 8 | S1/S3/S4 succeeded in work, then exited `exitCode=1` (`greenlet.error: cannot switch to a different thread`) | Strands runs `@tool` calls in worker threads while `main.py`'s `finally: close()` ran on the main thread | Refactored `BrowserSession` to pin init, all 8 browser tools, and `close()` onto one dedicated `ThreadPoolExecutor(max_workers=1)` |
| 9 | S2 link in Telegram opened `404 Not found` (`.../index.html**`) | Gemini wrapped bare URLs in `**...**` markdown and Telegram plain-text parser included trailing `**` in URL | Built `markdown_to_telegram_html()` stripping bold/italic around URLs + sending clean Telegram HTML + inline `Open Live Website` buttons |
| 10 | CDK deploy rollback updating `StrataComputeStack` env | Changing TaskDefinition env mutated the cross-stack export imported by `StrataWorkflowStack` | Kept TaskDefinition env stable (used code default `"strata/telegram"`) so IAM policy updated cleanly in-place |

---

## 7. Measured Evaluation & Cost Summary

- **Live Step Functions Benchmark Results (`eval/results/2026-12-13_S*.csv`):**
  - **S1 (`saucedemo.com` -> Sauce Labs Onesie):** `5/5` (**100%**), p50 `91.81s`, avg agent `20.94s`, `14.0` tools, avg `$0.000287`
  - **S2 (NUTECH Cloud Club static HTTPS site):** `1/1` (**100%**), `85.64s`, avg agent `19.32s`, `3.0` tools, `$0.000265`
  - **S3 (`books.toscrape.com` Travel -> `openpyxl` `.xlsx` -> S3):** `5/5` (**100%**), p50 `117.66s`, avg agent `43.45s`, `13.6` tools, avg `$0.000595`
  - **S4 (Scheduled `Asia/Karachi` price monitor + `strata-kv`):** `1/1` + `1/1` live `14:47 PKT` EventBridge trigger (**100%**), `85.62s`, `4.0` tools, `$0.000227`
- **Cost & Zero-Idle Proof:**
  - Idle compute: **`$0.00/hr`** (0 NAT Gateways, 0 running ECS tasks verified after every run).
  - Fixed monthly overhead: `$0.80/mo` (2 Secrets Manager secrets) + `~$0.07/mo` (ECR storage).
  - AWS Cost Explorer net billed spend (Dec 1–13, 2026): **`$0.00`** (covered by Free Tier + `$120.00` active AWS credits).

---

## 8. Viva / Presentation Defense Q&A (18 Questions & Crisp Answers)

1. **Q: Why did you use ECS Fargate instead of AWS Lambda to run the AI agent?**  
   *A:* Running headless Chromium + Playwright (`~686 MB` container) plus multi-step browsing and interactive 5-minute human takeover fits cleanly in ephemeral Fargate (`1 vCPU / 2 GB`, full Linux `/tmp` sandbox, no 250 MB zip limit, clean container teardown) while still costing `$0.00/hr` when idle.

2. **Q: Why did you choose Standard Step Functions instead of Express Workflows?**  
   *A:* Standard workflows support **native `.sync` (`RUN_JOB`) integration** with ECS Fargate, **exact-once execution-name idempotency** (`name=task_id`), long durations (up to 1 year vs Express's 5-minute cap — critical for human takeover), and full visual execution history in the AWS Console.

3. **Q: How do you guarantee `$0/hr` idle cost when using a VPC with Fargate?**  
   *A:* We configured `StrataVpc` with `nat_gateways=0` and public-only subnets, launching Fargate tasks with `assignPublicIp=ENABLED` and an outbound-only Security Group (`allow_all_outbound=True`, zero inbound rules). That avoids the `~$32/month` NAT Gateway charge while keeping containers unreachable from inbound internet traffic.

4. **Q: What happens if Telegram retries a webhook or SQS delivers a message twice?**  
   *A:* Double-layer idempotency. First, `strata-ingest` writes `update_id` to `strata-updates` with `ConditionExpression="attribute_not_exists(update_id)"` — duplicate Telegram webhooks return `200 {"duplicate": true}` immediately. Second, `strata-starter` starts Step Functions with `name=task_id` — duplicate SQS deliveries hit `ExecutionAlreadyExists`, which is treated as a clean no-op.

5. **Q: How does your Muse-style Live Browser Viewing & Takeover work without running an always-on VNC/WebSocket server?**  
   *A:* On every Playwright action (and every ~0.9s during takeover), the ephemeral Fargate container pushes a compressed JPEG viewport frame (`~40 KB`) to private S3 (`live/{task_id}/frame.jpg`) and updates live step metadata in DynamoDB. The serverless `/live/{task_id}` page polls the frame and posts user clicks `(x, y)`, typing, scrolls, or URL navigations into DynamoDB `human_actions`, which the live Playwright thread executes directly inside Chromium. Zero always-on servers, zero idle cost!

6. **Q: How do you prevent an autonomous agent from looping infinitely and burning AWS credits?**  
   *A:* Four independent layers: (1) per-chat atomic DynamoDB **30 tasks/day cap**, (2) SQS trigger **`max_concurrency=3`**, (3) in-container `TaskBudget` (**35 tool calls / 9 min** wall-clock), and (4) Step Functions hard **`720s` timeout** + AWS Budgets alerts at `$10/$50/$100`.

7. **Q: Why did you pivot away from Amazon Bedrock & AgentCore, and is this still a true AWS Cloud Computing project?**  
   *A:* AWS Support formally denied Bedrock/AgentCore quota restoration (`0.0` quotas) on Dec 9, 2026 (documented with email evidence in `docs/DECISIONS.md`). Over 95% of Strata runs on 15 native AWS services orchestrated via 5 AWS CDK stacks; only the stateless LLM inference call goes to Google `gemini-3.5-flash-lite` via a pluggable Strands model adapter whose key lives in AWS Secrets Manager. Swapping back to Bedrock Nova is a 3-line model-adapter change.

8. **Q: Why didn't you make the S3 bucket public to host S2 websites?**  
   *A:* S3 enforces `BlockPublicAccess.BLOCK_ALL` as a security best practice. Instead of public buckets (and because CloudFront required account verification), `strata-sites` Lambda serves `GET /sites/{proxy+}` over API Gateway's built-in HTTPS with IAM read restricted exclusively to `sites/*` and strict `..` path-traversal rejection.

9. **Q: Why is end-to-end latency ~85–120s when the agent itself only takes 16–45s?**  
   *A:* ~65–74 seconds is cold-start Fargate provisioning + pulling the `686 MB` Playwright Chromium image from ECR. That's the fundamental cloud trade-off between **always-on compute** (low latency, `$30–$50/month` idle) vs **ephemeral zero-idle compute** (`$0/hr` idle, `$0.0003/task`). In production, enabling Fargate Seekable OCI (SOCI) lazy image loading or a warm pool would cut cold start by ~50%.

10. **Q: What happens if a Fargate container crashes mid-task?**  
    *A:* Step Functions `RunAgent` catches `States.ALL` -> transitions to `MarkFailed` (sets `status=FAILED` in DynamoDB) -> invokes `NotifyFailed` (sends a clean apology with `task_id` to Telegram and emits `TaskSuccess=0` EMF metric) -> trips the `strata-workflow-failed` CloudWatch Alarm -> emails the admin via SNS `strata-alerts`.

11. **Q: What was the hardest technical bug you debugged?**  
    *A:* Playwright's `greenlet.error: cannot switch to a different thread` during container shutdown. Strands executed `@tool` functions on worker threads, where `sync_playwright().start()` initialized, and then `main.py`'s `finally` block tried to call `close()` on the main thread — crashing exit code `1` even after S1/S3 had already succeeded! Pinning all Playwright ops and teardown to a single `ThreadPoolExecutor(max_workers=1)` fixed it cleanly and raised S1/S3 Step Functions pass rates to `100%`.

12. **Q: How is CI/CD implemented and why GitHub Actions instead of CodeBuild?**  
    *A:* Account CodeBuild concurrent builds quota was `0.0`. We implemented two GitHub Actions workflows: `ci-cd.yml` runs `pytest -v` (22 tests) and `cdk synth` across all 5 stacks on every push/PR (with optional `workflow_dispatch` `cdk deploy`), and `build-agent.yml` builds `agent/Dockerfile` and pushes `:latest` + `:<short-sha>` to Amazon ECR `us-west-2`.

13. **Q: How do you protect secrets in a public GitHub repository?**  
    *A:* Zero secrets, zero `.env` files, and zero AWS Account IDs are committed (hardened `.gitignore`). Runtime secrets live exclusively in AWS Secrets Manager (`strata/telegram`, `strata/llm`), and CI/CD credentials live in GitHub Repository Secrets.

14. **Q: How does S4 remember previous values across runs if every Fargate container is destroyed?**  
    *A:* Containers are stateless, while state is externalized to DynamoDB. `agent/tools/kv.py` provides `kv_get` and `kv_set` backed by the `strata-kv` DynamoDB table (partitioned by `chat_id` + `key`), so daily EventBridge runs compare today's scraped price against the stored baseline.

15. **Q: How does observability work and how did you verify alarms?**  
    *A:* `strata-notify` emits CloudWatch Embedded Metric Format (EMF) logs into namespace `Strata` (`TaskDuration`, `TaskSuccess`, `ToolCalls`, `TaskCostUSD`), displayed alongside SQS, Step Functions, and Lambda metrics on CloudWatch Dashboard `strata-dashboard`. We verified live `ALARM` transitions on `strata-dlq-not-empty` (via poison SQS test) and `strata-workflow-failed` (via deliberate failing execution), connected to SNS email `strata-alerts`.

16. **Q: How does `/cost` calculate spend vs AWS Billing?**  
    *A:* `strata-notify` records `duration_s * $0.00001371` (`us-west-2` Fargate 1 vCPU / 2 GB rate stored in `infra/costs.yaml`) on each `strata-tasks` item, and `/cost` sums today's UTC tasks in real time. We reconciled this against AWS Cost Explorer (`$0.00` net billed spend due to Free Tier + `$120.00` credits).

17. **Q: How do you ensure zero lingering costs after the course ends?**  
    *A:* All 5 CDK stacks support full teardown (`cdk destroy --all --force`), followed by deleting the 2 Secrets Manager secrets (`--force-delete-without-recovery`), ECR repo, S3 bucket, and log groups, then verifying `$0.00/day` in Cost Explorer after 48 hours.

18. **Q: How does Strata handle ambiguous shopping or login tasks without hallucinating?**  
    *A:* System prompt Rule 9 instructs Strata to call `request_human_help(reason)` on any tie, preference ambiguity, or login wall. That tool automatically photographs the live browser page, sends it to Telegram, pauses Fargate (`WAITING_HUMAN`), and lets the user either reply via `/reply <choice>` or click **Take Over Browser** directly.
