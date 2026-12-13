# Strata — End-to-End Implementation Plan

> **Pivot Notes (see `docs/ROADMAP.md` and `docs/DECISIONS.md` for live source of truth):**
> 1. **2026-12-07 (Phase 1.8):** Pivoted from `us-east-1` + AgentCore to **`us-west-2`** + **ephemeral per-task ECS Fargate containers** (`ecs:runTask.sync`) after `0.0` quotas and >33h Support delay.
> 2. **2026-12-13 (Phase 2.8):** Pivoted LLM inference from AWS Bedrock Nova 2 Lite to **Google `gemini-3.5-flash-lite`** (key in `us-west-2` AWS Secrets Manager `strata/llm`) after AWS Accounts & Billing declined the Bedrock/AgentCore quota request on Dec 9.

## Goal Description

Build **Strata**, an autonomous AI agent platform on AWS (`us-east-1`) for CS471 (NUTECH Islamabad), enabling a user to dispatch plain-language tasks from Telegram. Tasks flow through a durable, deduplicated serverless intake pipeline into an isolated Amazon Bedrock AgentCore Runtime running a Python 3.12 Strands agent backed by Amazon Nova 2 Lite, AgentCore Browser (Playwright over CDP), AgentCore Code Interpreter, S3/CloudFront artifact delivery, and EventBridge Scheduler.

This plan operationalizes [ROADMAP.md](file:///D:/%5BProject%5D/Strata/ROADMAP.md) and [4 week Cloud Compiting Project Proposal.docx](file:///D:/%5BProject%5D/Strata/4%20week%20Cloud%20Compiting%20Project%20Proposal.docx) into an execution blueprint reflecting all locked architectural, security, and scope decisions.

---

## Locked Design Decisions (From Requirements Interview)

| Area | Locked Decision | Implementation Impact |
|---|---|---|
| **Schedule & Scope** | Full 4-week core (~18–20 hrs/week): Phases 0–9 + Phase 11 | Target all 4 core scenarios (`S1`–`S4`), observability, CI/CD, and `N=10` evaluation. Stretch only if >= 3 working days remain. |
| **Local Toolchain** | `uv 0.11.7` -> pinned Python `3.12` `.venv`; AWS CLI v2 via `winget`; Node `v24.14.0` + `aws-cdk` | Keeps system Python `3.13.14` untouched while matching Lambda and AgentCore Python 3.12 runtimes. |
| **AWS Account & Budget** | Account active, ~$160 credits applied; region `us-east-1`; profile `strata` | Root MFA + `strata-dev` IAM user + `$10 / $50 / $120` AWS Budgets alerts before any billable API call. |
| **Repository Security** | **Public** GitHub repo `strata` | `.bedrock_agentcore.yaml`, `.env`, `*.pem`, `cdk.out/`, and account IDs/ARNs MUST stay gitignored and out of committed code/docs. |
| **S1 Alignment** | `https://www.saucedemo.com` (cheapest item: **Sauce Labs Onesie**) | Align demo prompt, evaluation assertions, and final report wording away from the proposal's "laptop bag" example. |
| **Browser Gate (DG-5)** | Plan A (`AgentCoreBrowser`) -> Plan B (custom Playwright CDP tools) -> conditional escalation | Escalate to Claude / Nova Act only if Plan B < 7/10 **and** Gate G1 confirms credit eligibility. |
| **Stretch Priority** | **Stretch A: Human Takeover** (AgentCore Browser live-view + Step Functions `waitForTaskToken`) | Only attempted after Phase 9 passes with >= 3 days buffer. |

> [!IMPORTANT]
> **Public Repository Guardrail:** Because `strata` will be a **public** GitHub repository, **never** commit `.bedrock_agentcore.yaml`, AWS Account IDs, runtime ARNs, bot tokens, or secret strings. All infrastructure and scripts will resolve account IDs dynamically via `sts:GetCallerIdentity` / CDK context and fetch runtime configuration from AWS SSM Parameter Store and Secrets Manager.

> [!CAUTION]
> **Execution Protocol:** Per `ROADMAP.md` Section 0, execution proceeds **strictly one step at a time** (`phaseN.step`). Every AWS CLI command that creates, modifies, deletes, or bills resources requires explicit `"go"` approval from paneer before execution. Every AWS API/CLI flag/CDK construct will be verified against current official AWS docs before writing code.

---

## Architecture Overview

```mermaid
flowchart LR
    TG["Phone (Telegram)"] -->|"HTTPS POST /telegram + secret header"| APIGW["API Gateway HTTP API"]
    APIGW --> INGEST["Lambda: strata-ingest"]
    INGEST -->|"Dedupe update_id + QUEUED"| DDB[("DynamoDB: updates, tasks, conversations, schedules, kv")]
    INGEST -->|"Enqueue task"| SQS["SQS: strata-tasks + DLQ"]
    EB["EventBridge Scheduler (Asia/Karachi)"] -->|"S4 scheduled prompt"| SQS
    SQS --> STARTER["Lambda: strata-starter"]
    STARTER -->|"StartExecution (id = task_id)"| SFN["Step Functions Standard: strata-task-workflow"]

    subgraph Workflow ["Step Functions Lifecycle"]
        direction TB
        MR["1. MarkRunning (DDB UpdateItem)"] --> RA["2. RunAgent (Lambda: strata-run-agent, 900s)"]
        RA -->|"Success"| NOTIFY["3. Notify (Lambda: strata-notify)"]
        RA -->|"Catch All"| MF["MarkFailed (DDB) -> Notify Error"]
        NOTIFY --> MD["4. MarkDone (DDB UpdateItem)"]
    end

    RA -->|"InvokeAgentRuntime"| ACR["AgentCore Runtime (Strands + Nova 2 Lite)"]
    ACR -->|"Converse API"| NOVA["Bedrock: us.amazon.nova-2-lite-v1:0"]
    ACR -->|"Playwright CDP"| ACB["AgentCore Browser"]
    ACR -->|"executeCode / executeCommand"| ACCI["AgentCore Code Interpreter"]
    ACR -->|"artifacts/* & sites/*"| S3["S3 Artifacts Bucket"]
    S3 -->|"OAC sites/*"| CF["CloudFront Distribution"]
    NOTIFY -->|"sendMessage (chunked <= 4096)"| TG
```

---

## Proposed Changes (Phased Blueprint)

### Phase 0: Workstation, Repo Skeleton, and Accounts (~2 h)
**Goal:** Verified local Python 3.12 + AWS CLI v2 toolchain, IAM sandbox user `strata-dev`, and initialized public GitHub repository.

- **Environment Setup:**
  - Verify `uv python install 3.12` and create `.venv` (`uv venv --python 3.12`).
  - Install AWS CLI v2 (`winget install Amazon.AWSCLI`) and CDK CLI (`npm i -g aws-cdk`).
  - Install Python dependencies inside `.venv`: `boto3`, `bedrock-agentcore`, `bedrock-agentcore-starter-toolkit`, `strands-agents`, `strands-agents-tools`, `playwright`, `pytest`, `aws-cdk-lib`, `constructs`, `pyyaml`, `requests`.
- **AWS Hygiene (Console + CLI):**
  - Enable root MFA, create IAM user `strata-dev` with `AdministratorAccess`, configure `aws configure --profile strata` (`us-east-1`, `json`).
- **Repository Files (`[NEW]`):**
  - `AGENTS.md`, `PROGRESS.md`, `DECISIONS.md`, `README.md`, `.gitignore` (explicitly excluding `.bedrock_agentcore.yaml`, `.venv/`, `cdk.out/`, `.env`, `*.pem`, `eval/results/*.png`).
  - Skeleton directories: `infra/`, `services/{ingest,starter,run_agent,notify,scheduler_cmds,common}/`, `agent/tools/`, `scripts/`, `eval/results/`, `tests/`, `docs/report/`.
  - Push initial commit to public GitHub repo `strata`.

---

### Phase 1: Feasibility Gates — GO / NO-GO (Days 1–3, ~4 h)
**Goal:** Empirically validate credits, Bedrock model calling, Code Interpreter capabilities, and AgentCore Browser automation before building infrastructure.

- **G1 (Credits & Budgets):**
  - Check Billing -> Credits for Bedrock and AgentCore coverage.
  - Create three monthly AWS Budgets alerts (`$10`, `$50`, `$120`) at 100% actual cost.
  - `[NEW] scripts/gate_1_nova.py`: Call Bedrock Converse with `us.amazon.nova-2-lite-v1:0`, `temperature=0`, `maxTokens=3000`, and one sample tool (`get_time`); assert `toolUse` block returned. Verify next-day Cost Explorer credit offset.
- **G2 (Code Interpreter):**
  - `[NEW] scripts/gate_2_code_interpreter.py`: Start `aws.codeinterpreter.v1` session, run `executeCommand` (`echo hi && python3 --version`), `executeCode` (`import openpyxl, pandas`), test `writeFiles`/`readFiles` round-trip and outbound internet/pip behavior, always `stop_code_interpreter_session` in `finally`.
- **G3 (Browser CDP):**
  - `[NEW] scripts/gate_3_browser.py`: `browser_session("us-east-1")` -> Playwright `connect_over_cdp` -> `https://www.saucedemo.com` -> log in (`standard_user`/`secret_sauce`) -> print 6 item names & prices -> save screenshot -> close in `finally`.
- **Telegram Bot & Gate Report:**
  - Create bot via `@BotFather` (keep token strictly in local mental/password store until Secrets Manager in Phase 2).
  - Record G1/G2/G3 outcomes in `DECISIONS.md`.

---

### Phase 2: Core Chat Loop (~10 h, Week 1)
**Goal:** End-to-end Telegram webhook -> DynamoDB deduplication -> SQS -> temporary `worker_v0` -> Nova 2 Lite reply.

- **CDK Infrastructure (`infra/`):**
  - `[NEW] infra/app.py` and `[NEW] infra/stacks/core_stack.py` (`StrataCoreStack`):
    - DynamoDB (on-demand): `strata-updates` (pk `update_id`, TTL 24h), `strata-tasks` (pk `task_id`, GSI `chat_id` + `created_at`), `strata-conversations` (pk `chat_id`, sk `ts`, TTL 30d).
    - SQS `strata-tasks` + `strata-tasks-dlq` (`maxReceiveCount=3`).
    - S3 artifacts bucket (Block Public Access, SSE-S3, 7-day expiration lifecycle, `RemovalPolicy.DESTROY` + `auto_delete_objects=True`).
    - SSM parameter `/strata/allowed_chat_ids`; Secrets Manager reference `strata/telegram` (`bot_token`, `webhook_secret`).
  - `[NEW] infra/stacks/api_stack.py` (`StrataApiStack`): HTTP API `POST /telegram`, Lambdas `strata-ingest` and temporary `worker_v0`.
- **Lambda Services (`services/`):**
  - `[NEW] services/common/{telegram.py,ddb.py,config.py,logging.py}`
  - `[NEW] services/ingest/handler.py`: Validate `X-Telegram-Bot-Api-Secret-Token` (403 on mismatch), filter non-message updates, allowlist check (reply with chat ID if unauthorized), inline `/start`, `/help`, `/status`, conditional DynamoDB put dedupe on `update_id`, enqueue `{task_id, chat_id, text}` to SQS, reply `"Working on it..."`, return `200` fast.
  - `[NEW] services/worker_v0/handler.py`: Temporary SQS consumer calling Nova 2 Lite Converse API with last 10 turns from `strata-conversations` and replying in `<= 4096`-char chunks.
- **Setup & Tests:**
  - `[NEW] scripts/set_webhook.py` and `[NEW] tests/test_ingest.py`.
  - Tag milestone `v0-chat-loop`.

---

### Phase 3: AgentCore Runtime + Code Tools, Scenario S2 (~12 h, Week 2)
**Goal:** Host the Strands agent on AgentCore Runtime with Code Interpreter tools and S3/CloudFront publishing for Scenario S2.

- **Agent Runtime (`agent/`):**
  - `[NEW] agent/main.py`: `BedrockAgentCoreApp()` + `@app.entrypoint` using `BedrockModel(model_id="us.amazon.nova-2-lite-v1:0", temperature=0, max_tokens=3000)` returning `{answer, artifacts, metrics}`.
  - `[NEW] agent/prompts.py`: Step-by-step execution rules, tool-first behavior, artifact reporting, stop-if-stuck-twice guard.
  - `[NEW] agent/tools/budget.py`: Shared tool decorator enforcing `max_calls=25` and `wall_clock=480s` (`"LIMIT REACHED: finish now and report what you have."`).
  - `[NEW] agent/tools/code_tools.py`: `@tool` wrappers (`run_shell`, `run_python`, `write_file`, `read_file`, `list_files`) backed by one lazy Code Interpreter session per task, stopped in `finally`, output truncated to ~8,000 chars.
  - `[NEW] agent/tools/artifacts.py`: `save_artifact(sandbox_path)` -> S3 `artifacts/{task_id}/{name}` (24h presigned URL); `publish_site(sandbox_dir)` -> S3 `sites/{task_id}/...` with MIME types -> CloudFront URL.
- **CDK & Runtime Deployment:**
  - Extend `StrataCoreStack` with CloudFront distribution (Origin Access Control serving only `sites/*`) and AgentCore Runtime Execution Role (verifying exact trust/permission policies from current AWS docs, including both Nova foundation-model and `us.` inference-profile ARNs).
  - Deploy via `agentcore configure` + `agentcore launch`, store runtime ARN in SSM `/strata/agent_runtime_arn`.
  - `[NEW] services/run_agent/handler.py` (`strata-run-agent`, 512 MB, 900s timeout, `retries={"max_attempts": 1}`, bundled latest `boto3` layer/asset).
  - Verify **S2** ("Cloud Club" one-page static site -> live CloudFront URL) and add to `[NEW] eval/scenarios.yaml`.

---

### Phase 4: Step Functions Workflow (~10 h, Week 2)
**Goal:** Replace `worker_v0` with durable SQS -> Starter Lambda -> Step Functions Standard state machine -> Notify Lambda.

- **CDK & Lambdas:**
  - `[NEW] infra/stacks/workflow_stack.py` (`StrataWorkflowStack`): Step Functions **Standard** `strata-task-workflow` (`MarkRunning` -> `RunAgent` [930s timeout, retry only Lambda service/throttle errors `MaxAttempts=2`, catch all -> `MarkFailed`] -> `Notify` -> `MarkDone`).
  - `[NEW] services/starter/handler.py`: SQS trigger (`batch_size=1`, `max_concurrency=3`), calls `StartExecution` with `name=task_id` for idempotency.
  - `[NEW] services/notify/handler.py`: Chunked Telegram replies (`<= 4096` chars) + artifact links, or friendly failure notice + `task_id`.
  - Add `/status` last-task lookup, per-chat daily atomic DynamoDB task cap (default 30), and Lambda reserved concurrency (`5`).
  - Verify failure paths (exception, forced timeout, poison SQS -> DLQ, duplicate SQS -> single execution) and tag `v1-pipeline`.

---

### Phase 5: Browser Tools, Scenarios S1 & S3 (~16 h, Week 3 — Highest Risk)
**Goal:** Add cloud browser automation and validate reliability on S1 (`saucedemo.com`) and S3 (`books.toscrape.com`).

- **Plan A (`agent/tools/browser_tools.py`):**
  - Integrate `AgentCoreBrowser(region="us-east-1")` from `strands_tools.browser`, ensuring explicit session termination in `finally`.
  - Run **S1** 10 times via script; evaluate **Decision Gate DG-5** (`>= 7/10` -> keep Plan A).
- **Plan B (if DG-5 < 7/10):**
  - Custom generic Playwright CDP tools (`open_url`, trimmed `page_text` ~6,000 chars + interactive element list, `click`, `fill`, `press`, `wait_for`, `screenshot` to S3, `extract_table`) with one `browser_session` closed in `finally`. Re-run 10-run S1 benchmark.
  - Conditional escalation ladder only if Plan B still fails DG-5: prompt/element tuning -> Claude/Nova Act (only if G1 confirms credit coverage) -> scope/honest reporting.
- **S3 Execution & Cost Guard:**
  - Run **S3** 10 times (`books.toscrape.com` Travel page 1 -> `openpyxl` or G2-verified format -> presigned S3 link).
  - Verify zero orphaned browser/interpreter sessions post-run. Log results in `eval/results/` and `DECISIONS.md`; tag `v2-browser`.

---

### Phase 6: Scheduled Tasks, Scenario S4 (~4 h, Week 3)
**Goal:** Cron scheduling in `Asia/Karachi` via Telegram commands + EventBridge Scheduler + persistent KV memory.

- `[NEW] services/scheduler_cmds/handler.py` (invoked from `strata-ingest`): `/schedule HH:MM <prompt>`, `/schedules`, `/unschedule <id>`.
- Extend `StrataCoreStack` with `strata-schedules` and `strata-kv` DynamoDB tables + EventBridge Scheduler IAM role (`sqs:SendMessage`).
- `[NEW] agent/tools/kv.py`: `kv_get` / `kv_set` Strands tools.
- Verify **S4** live 2-minute-ahead schedule checking `"A Light in the Attic"` on `books.toscrape.com`.

---

### Phase 7: Observability & Cost Tracking (~6 h, Week 4)
**Goal:** Per-task token/duration/cost telemetry, CloudWatch dashboard + alarms, and `/cost` command.

- Extend `strata-tasks` & `strata-notify` to log duration, tool calls, input/output tokens, browser/interpreter seconds, estimated USD cost, and emit CloudWatch EMF metrics (`Strata` namespace).
- `[NEW] infra/costs.yaml` populated with live official AWS pricing verified on that day.
- `[NEW] infra/stacks/obs_stack.py` (`StrataObsStack`): CloudWatch dashboard + alarms (DLQ depth > 0, SFN failed > 0, Lambda errors) -> SNS email alert.
- Add admin-only `/cost` Telegram command and reconcile against Cost Explorer.

---

### Phase 8: CI/CD & IaC Consolidation (~8 h, Week 4)
**Goal:** Clean `cdk synth` / `cdk diff`, automated GitHub -> CodeBuild/CodePipeline deployment, and verified teardown/rebuild.

- Consolidate all CDK stacks (`Core`, `Api`, `Workflow`, `Obs`) with zero hardcoded account IDs/secrets (safe for public GitHub).
- Evaluate current AWS docs for `aws_cdk.aws_bedrockagentcore.Runtime` vs `agentcore launch` in CodeBuild, record choice in `DECISIONS.md`.
- `[NEW] infra/stacks/pipeline_stack.py`: CDK Pipeline (or GitHub-webhook CodeBuild fallback) running `pytest`, `cdk synth`, and `cdk deploy`.
- Validate full `cdk destroy` + `cdk deploy` rebuild + `set_webhook.py`.

---

### Phase 9: Evaluation (~6 h, Week 4)
**Goal:** Quantitative `N=10` benchmark across `S1`–`S4`, cost reconciliation, and quota-safe concurrency test.

- `[NEW] eval/run_eval.py`: Trigger `N=10` Step Functions executions per scenario (`S1`–`S4`), poll DynamoDB, export `eval/results/<date>_<scenario>.csv`.
- Generate summary tables and `matplotlib` charts (success rate, p50/p95 latency, avg cost/task, failure taxonomy) into `docs/`.
- Reconcile total spend vs Cost Explorer; check Service Quotas before running 5 / 10 / 20 concurrency test.

---

### Phase 10: Stretch A — Human Takeover (Conditional: Only if >= 3 Working Days Remain)
- Read current AgentCore Browser live-view docs before designing.
- Add `request_human_help` tool + Step Functions `.waitForTaskToken` pause + minimal S3/CloudFront takeover page calling `SendTaskSuccess`.

---

### Phase 11: Documentation, Report & Demo (~8 h, Last 3–4 Days)
- `[NEW] README.md` (setup, architecture, CI/CD, cost, teardown — scrubbed of private identifiers).
- `[NEW] docs/architecture.png`, `[NEW] docs/report/` (all 9 sections with measured data & honest limitations), `[NEW] docs/demo-script.md` (<= 5-minute walkthrough + backup video), and post-grading teardown checklist.

---

## Verification Plan

### Automated Tests
- `pytest` (unit tests for `strata-ingest` auth/dedupe/allowlist/commands, `strata-starter`, `strata-notify` chunking, budget decorator, KV/artifact helpers).
- `cdk synth` and `cdk diff` before every deployment and in CI.
- `scripts/gate_1_nova.py`, `scripts/gate_2_code_interpreter.py`, `scripts/gate_3_browser.py` during Phase 1.
- `eval/run_eval.py` (`N=10` per scenario `S1`–`S4`) during Phase 9.

### Manual Verification
- AWS Billing -> Credits & Budgets console screenshots/confirmations (`$10 / $50 / $120`).
- Live Telegram phone tests for `v0-chat-loop`, `S1`–`S4`, `/status`, `/schedules`, `/cost`, and forced failure handling.
- Step Functions visual graph, CloudWatch dashboard + triggered alarm email, and verification of zero orphaned AgentCore Browser/Code Interpreter sessions after runs.
- Final `cdk destroy` + `agentcore destroy` + Cost Explorer `$0` confirmation post-grading.
