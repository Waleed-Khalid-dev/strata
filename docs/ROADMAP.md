# STRATA: End-to-End Build Roadmap

> **For Antigravity.** Read this whole file before doing anything. You are the build guide and pair-programmer for a 5th-semester student (Waleed) building **Strata**, an autonomous AI agent platform on AWS, for his Cloud Computing course (CS471, NUTECH Islamabad). He will talk back and forth with you. You do the work on his computer. For AWS Console work, you guide him step by step.
>
> Roadmap prepared 2026-12-05. AWS changes fast: where this file names an API, CLI flag or CDK construct, **check the current official docs before using it** (see section 0.4).

---

## 0. How this works

### 0.1 Roles

| Tag | Who | What |
|---|---|---|
| **[AG]** | Antigravity | Create files, write and test code, run local commands, git, CDK, `agentcore` CLI, read-only AWS CLI queries. |
| **[YOU]** | The student | Anything in the AWS Console, the Telegram app, billing pages, approving connections, typing secrets. |
| **[BOTH]** | Both | You propose, he approves, you run, he confirms. |

### 0.2 Working agreement (rules you must follow)

1. **One step at a time.** Announce the step ID (e.g. `2.3`), who does it, and what "done" looks like. Do not jump ahead.
2. **Plan, then act.** At the start of each phase, use Planning mode: show a short plan and wait for "go". Use Fast mode for small edits.
3. **Console steps** use this format: **Where** (exact page) → **Do** (numbered clicks) → **You should see** → **Paste back** (what evidence you need: text or screenshot). Never assume a console step is done without his confirmation and evidence.
4. **AWS CLI:** read-only commands (`describe`, `list`, `get`, `logs tail`, `sts get-caller-identity`) may be run after you ask once per phase. Anything that **creates, changes, deletes or costs money** (`cdk deploy`, `agentcore launch`, `create`, `put`, `delete`): show the exact command, say what it does and any cost, and **wait for "go"**.
5. **Secrets:** never ask him to paste a bot token, access key or secret into chat. Never print secrets in terminal output. Never commit `.env`, credentials or tokens. Secrets live in AWS Secrets Manager and are entered by him in the console.
6. **Docs first.** Before using any AWS API, CLI flag or CDK construct, open the current official docs and confirm names and parameters. If reality differs from this file, follow the docs, write the change in `DECISIONS.md`, and tell him in one sentence.
7. **Prove it.** Never say a step works without evidence (test output, log line, screenshot, URL that loads). Every step ends with its acceptance test, then update `PROGRESS.md` and commit (`git commit -m "phaseN.step: ..."`).
8. **When something fails:** read the exact error → check logs (`aws logs tail <group> --since 10m`) → state a hypothesis → fix. After **two failed attempts**, stop, summarize what you tried, and ask him for evidence or a decision. Do not thrash.
9. **Cost guard:** every resource that bills (browser sessions, code interpreter sessions, Fargate, NAT gateways, CloudFront, Secrets) must have a cleanup path. Warn before creating anything with a standing hourly cost. Never create NAT Gateways.
10. **Scope discipline:** core before stretch. If a phase runs over its time budget by 50%, say so and propose a cut (see section 9).
11. **Teaching tone:** he is learning. One sentence of "why" when a new concept appears. No lectures. Keep answers short and concrete.
12. **Honest reporting:** report failures and measured success rates exactly as they are. This project's evaluation depends on honest numbers.

### 0.3 Conversation commands the student can use

`status` (where are we) · `explain <x>` · `back` (undo last step) · `skip` (move on, log it) · `stuck` (switch to debugging protocol) · `cost` (estimate spend so far) · `cut scope` (propose what to drop) · `go` (approve the proposed command/plan).

### 0.4 Antigravity settings to set first [YOU, guided by AG]

- Put this file at the repo root as `ROADMAP.md`, and create a short `AGENTS.md` (template in Appendix A). Antigravity reads `AGENTS.md` / `GEMINI.md` at the workspace root; rules can also live in `.agents/rules/*.md` and slash-command workflows in `.agents/workflows/*.md` (folder names have varied between versions: check which one your version uses).
- **Terminal Command Auto Execution → "Request Review"** for the whole project. AWS commands can cost money; he approves each one. (Allow-list only harmless commands like `git status`, `ls`, `aws sts get-caller-identity`.)
- Keep the agent inside the workspace folder.

### 0.5 First message to paste into Antigravity

```
Read ROADMAP.md fully. You are my build guide for the Strata project. Follow section 0 (working agreement) strictly.
My OS is: <Windows/macOS/Linux>. Start at Phase 0, step 0.1. Create PROGRESS.md and DECISIONS.md from the templates in Appendix B, then begin.
```

---

## 1. The project on one page

**What:** Strata lets a user send a plain-language task from Telegram. An AI agent (Google **Gemini 3.5 Flash-Lite**, orchestrated with the Strands Agents SDK, executed inside an ephemeral per-task AWS ECS Fargate container) completes it by using an isolated headless **browser** (Playwright Chromium) and an isolated **code/terminal sandbox**, then sends back the result. Containers run one per task and exit immediately when done.

**Core scenarios (must work, weeks 2 to 3):**

| ID | Scenario | Tools used |
|---|---|---|
| S1 | **Web shopping** on a practice store: find the cheapest item, add to cart, test checkout | Browser (Playwright) |
| S2 | **Build and publish**: build a one-page website and return a public link | Code sandbox, S3, CloudFront |
| S3 | **Cross-tool research**: compare products on a catalog page, build a spreadsheet by script, send the file | Browser, code sandbox, S3 |
| S4 | **Scheduled task**: check a price every morning and message if changed | EventBridge Scheduler, all tools |

**Stretch (only if core is done and measured):** human takeover of the live browser (task-token pause + screenshot/control page); concurrency test (up to 20 tasks, within Fargate/Lambda quotas); Cognito multi-user accounts.

**Success criteria for the course:** deployed system; code and IaC in GitHub; architecture diagram; final report with **measured** success rate, latency and cost per task; live demo.

**Constraints:** **$120.00** active AWS credit (verified to cover ECS/Fargate, ECR, CodeBuild, Lambda, Step Functions, S3, CloudFront, Secrets Manager, CloudWatch); 4 weeks; solo student; region **us-west-2** (pivoted from `us-east-1` + Bedrock/AgentCore after AWS Dec 9 quota denial).

---

## 2. Architecture

```
Phone (Telegram app)
   │  HTTPS webhook (secret-token header)
   ▼
API Gateway (HTTP API) ──► Lambda strata-ingest ──► DynamoDB (dedupe update_id, create task row)
                                  │ enqueue                 ▲
                                  ▼                         │
                        SQS strata-tasks (+ DLQ) ◄── EventBridge Scheduler (S4, daily tasks)
                                  │
                                  ▼
                        Lambda strata-starter ──► Step Functions (Standard) strata-task-workflow
                                                     │ 1 MarkRunning  (DynamoDB UpdateItem)
                                                     │ 2 RunAgent ──► ECS Fargate RunTask (.sync, public subnet, no NAT)
                                                     │                    │ Strands Agent (Python 3.12 container, built via CodeBuild -> ECR)
                                                     │                    ├─► Google Gemini 3.5 Flash-Lite (OpenAI-compat API, key in Secrets Manager strata/llm)
                                                     │                    ├─► Local Playwright Chromium (closed in finally)
                                                     │                    ├─► Isolated shell / Python / files (/tmp workspace)
                                                     │                    └─► S3 artifacts bucket ─► CloudFront (sites/*)
                                                     │                        (writes answer/metrics to DynamoDB before exit)
                                                     │ 3 Notify ──► Lambda strata-notify ──► Telegram sendMessage
                                                     └ 4 MarkDone / MarkFailed (DynamoDB)

Cross-cutting: CloudWatch (logs, dashboard, alarms) · AWS Budgets · Secrets Manager · SSM Parameter Store
               · CDK (IaC) · CodePipeline/CodeBuild (CI/CD + ECR image build) · per-task cost record in DynamoDB
```

**Why this shape:** the webhook Lambda returns within a second (Telegram retries slow webhooks); SQS decouples intake from work; Step Functions gives a visible, retry-safe lifecycle; each task launches an isolated ephemeral Fargate container (`ecs:runTask.sync`) that destroys itself on exit — scaling to zero at `$0` idle cost with zero NAT Gateways.

---

## 3. Fixed decisions (do not re-debate unless a gate fails)

| Topic | Decision |
|---|---|
| Region | `us-west-2` for everything (verified Fargate `100` burst rate, Phase 2 `v0-chat-loop` live) |
| Model | Google **Gemini 3.5 Flash-Lite** (`gemini-3.5-flash-lite`, API key stored in AWS Secrets Manager `strata/llm`) via OpenAI-compatible / Gemini SDK endpoint (pivoted from Bedrock Nova 2 Lite after AWS Dec 9 quota denial). |
| Agent framework | Strands Agents SDK (Python 3.12) |
| Agent hosting | Ephemeral per-task **AWS ECS Fargate** (`ecs:runTask.sync`, public subnet `assignPublicIp=ENABLED`, zero NAT Gateway, image built by CodeBuild -> ECR — no local Docker required) |
| Browser | Local Playwright + headless Chromium inside the isolated Fargate task (closed in `finally`) |
| Terminal/code | Isolated per-task Python/shell workspace inside the Fargate container (`openpyxl`, `pandas`, `matplotlib` preinstalled) |
| Language | Python 3.12 everywhere (Lambdas, agent container, CDK) |
| IaC | AWS CDK in Python |
| Chat | Telegram bot, webhook mode, allow-listed chat IDs |
| Workflow | Step Functions **Standard** (Express cannot wait for task tokens, needed for stretch takeover) |
| Naming | Resource prefix `strata-` |
| Demo targets | `https://www.saucedemo.com` (S1, cheapest item: Sauce Labs Onesie) and `https://books.toscrape.com` (S3, S4) |
| Never | NAT Gateway, always-on EC2 or 24/7 Fargate services, real payments, real personal accounts |

---

## 4. Facts checked (2026-12-13) and facts still to verify

**Checked against AWS CLI, live calls, and documentation:**

- AWS Support (Dec 9) formally declined restoring `0.0` Bedrock and AgentCore quotas on this account; `us-west-2` Bedrock was also zeroed. Inference pivoted to Google **`gemini-3.5-flash-lite`** via OpenAI-compatible API (`strata/llm` in Secrets Manager), verified live in `strata-worker-v0` (`v0-chat-loop`).
- AWS Credits (`$120.00` active through `10/19/2027`) explicitly cover ECS/Fargate, ECR, CodeBuild, Lambda, Step Functions, API Gateway, DynamoDB, SQS, S3, CloudFront, Secrets Manager, and CloudWatch.
- AWS Fargate quotas in `us-west-2` are active (`Fargate On-Demand Burst Launch Rate: 100.0`, `Fargate Spot Sustained Launch Rate: 20.0`).
- Step Functions Standard supports native synchronous ECS Fargate `arn:aws:states:::ecs:runTask.sync` without any polling Lambda.

**NOT verified yet: test early, never assume:**

| Item | Where it is tested |
|---|---|
| Exact CodeBuild -> ECR -> Fargate Playwright image build time & container startup latency | Phase 3 (steps 3.5–3.7) |
| Unit prices (Fargate vCPU/GB-second rates in `us-west-2`, Gemini Flash-Lite paid vs free tier) | Phase 7: copy from official pricing pages on the day |
| `gemini-3.5-flash-lite` reliability with Playwright tools (`S1`, `S3`) and 15 RPM pacing | Phase 5 decision gate DG-5 |
| Live Fargate task concurrency ceiling under account VPC/ENI/Fargate quotas & Gemini RPM | Phase 9 (step 9.4) |

---

## 5. Repository layout

```
strata/
├── README.md  AGENTS.md  pyproject.toml  .gitignore
├── docs/                     # All project docs: INDEX.md, ROADMAP.md, PROGRESS.md, DECISIONS.md, timeline.md, implementation_plan.md, proposals/, report/
├── infra/                    # CDK app (Python): stacks, constructs, costs.yaml
├── services/                 # Lambda code
│   ├── ingest/  worker_v0/  starter/  notify/  scheduler_cmds/
│   └── common/               # telegram.py, ddb.py, config.py, logging.py
├── agent/                    # Ephemeral Fargate container agent code
│   ├── Dockerfile  buildspec.yml  main.py  prompts.py  requirements.txt
│   └── tools/                # code_tools.py, browser_tools.py, artifacts.py, kv.py, budget.py
├── scripts/                  # gate_*.py smoke tests, set_webhook.py, helpers
├── eval/                     # scenarios.yaml, run_eval.py, results/
└── tests/                    # pytest unit tests
```

`.gitignore` excludes: `.venv/ node_modules/ cdk.out/ .env *.pem .bedrock_agentcore.yaml .DS_Store __pycache__/ eval/results/*.png` (keep CSVs). Repo is **public**: never commit AWS Account IDs, ARNs, or secrets.

---

## 6. Schedule (4 weeks) and effort

| Week | Phases | Approx. hours |
|---|---|---|
| 1 | 0 Workstation (done) · 1 Feasibility gates (done/pivoted) · 2 Core chat loop | 2 + 4 + 10 |
| 2 | 3 Fargate agent container + code tools (S2) · 4 Step Functions workflow | 12 + 10 |
| 3 | 5 Playwright browser tools (S1, S3) · 6 Scheduled task (S4) | 16 + 4 |
| 4 | 7 Observability + cost · 8 CI/CD · 9 Evaluation · 11 Docs/report/demo · 10 Stretch (only if time) | 6 + 8 + 6 + 8 |

Total core ≈ 76 hours ≈ 19 h/week. If he has fewer hours, apply the cut line in section 9 early rather than late.

---

## 7. Phases

Notation: **DONE WHEN** = acceptance test you must run and show. **Pitfalls** = known traps.

---

### PHASE 0: Workstation and accounts (Day 1, ~2 h) — **DONE**

| Step | Who | Action |
|---|---|---|
| 0.1–0.2 | BOTH | Verified OS (Windows), Node `v24.14.0`, Git `2.53.0`; installed CPython `3.12.13` via `uv` and `aws-cli/2.43.3` via `winget`. |
| 0.3–0.4 | YOU | Enabled root MFA, created `strata-dev` IAM user with `AdministratorAccess`, configured `--profile strata` (`us-east-1` -> overridden to `us-west-2` in Phase 1). |
| 0.5–0.6 | BOTH | Created repo skeleton, `.gitignore`, `AGENTS.md`, `PROGRESS.md`, `DECISIONS.md`; pushed `main` to public GitHub repo `Waleed-Khalid-dev/strata`. |
| 0.7 | AG | Created Python 3.12 `.venv` (`python -m venv`, using `pip` due to host IPv6 timeout under `uv`) and installed `boto3`, `strands-agents`, `playwright`, `pytest`, `aws-cdk-lib`, `constructs`, `pyyaml`, `requests`, and `aws-cdk` (`2.1149.0`). |

**DONE WHEN:** `aws sts get-caller-identity --profile strata` shows `strata-dev`; imports print `ok`; repo pushed (`7a33e69`).

---

### PHASE 1: Feasibility gates (Days 1 to 3, ~4 h) — **DONE (Pivoted to `us-west-2` + Ephemeral Fargate)**

| Step | Who | Action |
|---|---|---|
| 1.1 | YOU | **G1a: credits.** Confirmed `$100.00` (+ `$20.00` Budgets bonus = `$120.00` active through `10/19/2027`) covering Bedrock, ECS/Fargate, ECR, CodeBuild, Lambda, Step Functions, API GW, DynamoDB, SQS, S3, CloudFront, Secrets Manager, CloudWatch. |
| 1.2 | YOU | **Budgets:** Created `$10`, `$50`, `$100` monthly Cost Budgets with 100% actual email alerts. |
| 1.3–1.4 | AG/YOU | **G1 (`us-west-2`):** `us-east-1` Nova 2 Lite hit `0.0` quotas (`Operation not allowed`) even after Paid-plan upgrade and >33h Support wait. **`us-west-2`** (`2000` RPM) passed `scripts/gate_1_nova.py` (`2.11s`, `tool_use`) and appeared in Cost Explorer (`G1b`). **G1 = PASS (`us-west-2`).** |
| 1.5–1.6 | AG | **G2/G3 pivot:** `bedrock-agentcore` quotas remained `0.0` across `us-east-1`, `us-west-2`, and `us-east-2` after >33h Support wait. Verified `us-west-2` **AWS Fargate** (`100` On-Demand burst rate) is active. Pivoted sandbox execution to ephemeral per-task ECS Fargate containers (`ecs:runTask.sync`) with local Playwright Chromium + isolated `/tmp` workspace. |
| 1.7 | YOU | **Deferred to Step 2.3:** Create Telegram bot via `@BotFather` right before storing `strata/telegram` in Secrets Manager. |
| 1.8 | AG | **Gate Report** logged in `DECISIONS.md` and `timeline.md`. |

---

### PHASE 2: Core chat loop (Week 1, ~10 h, `us-west-2`)

Goal: message the bot from a phone and get a model reply, with duplicate-safe, allow-listed, queued intake. (The Fargate agent comes in Phase 3.)

| Step | Who | Action |
|---|---|---|
| 2.1 | AG | Create `infra/` CDK app (Python, region `us-west-2`). Stacks: `StrataCoreStack` (data + queues + secrets refs), `StrataApiStack` (API + Lambdas), later `StrataWorkflowStack`, `StrataObsStack`. |
| 2.2 | YOU | `cdk bootstrap aws://<ACCOUNT>/us-west-2 --profile strata` after AG shows the command and you say "go". |
| 2.3 | YOU | **BotFather + Secret (console):** Create bot in `@BotFather` (`/newbot`), then Secrets Manager (`us-west-2`) → Store a new secret → *Other type* → keys `bot_token` and `webhook_secret` (AG generates `webhook_secret`). Secret name: `strata/telegram`. |
| 2.4 | AG | `StrataCoreStack`: DynamoDB (on-demand) tables: `strata-updates` (pk `update_id`, TTL 24 h), `strata-tasks` (pk `task_id`; GSI `chat_id` + `created_at`), `strata-conversations` (pk `chat_id`, sk `ts`, TTL 30 d); SQS `strata-tasks` + DLQ (`maxReceiveCount=3`); S3 artifacts bucket (block public access, encryption, lifecycle expire 7 days, `RemovalPolicy.DESTROY` + `auto_delete_objects`); SSM parameter `/strata/allowed_chat_ids`; import secret with `Secret.from_secret_name_v2`. |
| 2.5 | AG | Lambda **`strata-ingest`** (Python 3.12, 256 MB, 10 s) behind an **HTTP API** route `POST /telegram`. Logic: (1) verify header `X-Telegram-Bot-Api-Secret-Token` equals `webhook_secret` else return 403; (2) ignore non-message updates; (3) if chat is not allow-listed, reply with "Not authorized. Your chat id is `<id>`" and stop; (4) handle `/start`, `/help`, `/status` inline; (5) dedupe by conditional put on `update_id` (duplicate → still return 200, do nothing); (6) create task row `QUEUED`; (7) send SQS message `{task_id, chat_id, text}`; (8) send "Working on it…" via Telegram; (9) return 200 fast. Always return 200 for anything Telegram should not retry. |
| 2.6 | YOU | Send any message to the bot → it replies with your chat id → put the id in SSM `/strata/allowed_chat_ids` (console or CLI, AG guides). |
| 2.7 | AG | `scripts/set_webhook.py`: read the secret via boto3 (`us-west-2`) and call Telegram `setWebhook` with `url=<ApiUrl>/telegram`, `secret_token`, `allowed_updates=["message"]`, `drop_pending_updates=true`; then `getWebhookInfo`. (Run only after "go".) |
| 2.8 | AG | Temporary Lambda **`worker_v0`** (SQS trigger): load the last 10 turns from `strata-conversations`, call `gemini-3.5-flash-lite` (via `strata/llm` in Secrets Manager), store the turn, reply on Telegram (split messages over 4096 chars). Replaced in Phase 4. |
| 2.9 | AG | Unit tests (pytest) for ingest: bad secret → 403; duplicate update → no second enqueue; unauthorized chat → rejection message; `/status` works. |

**DONE WHEN:** (a) from phone: "hello" → reply in ≲10 s; (b) replaying the same update body with `curl` does **not** create a second reply; (c) a poison message lands in the DLQ after 3 tries; (d) tests pass; `git tag v0-chat-loop`.

**Pitfalls:** `getWebhookInfo` showing `last_error_message` (wrong URL or 403 secret mismatch) · Telegram message limit is 4096 characters · keep `us-west-2` explicit in CDK and boto3 clients.

---

### PHASE 3: Ephemeral Fargate agent container with code tools, Scenario S2 (Week 2, ~12 h)

| Step | Who | Action |
|---|---|---|
| 3.1 | AG | `agent/main.py`: reads task payload from env (`TASK_ID`, `CHAT_ID`, `PROMPT`, `HISTORY_JSON`); fetches `strata/llm` from Secrets Manager; builds `Agent(model=OpenAIModel(... model_id="gemini-3.5-flash-lite", base_url="https://generativelanguage.googleapis.com/v1beta/openai/"), system_prompt=..., tools=[...])` (with 429 retry/backoff); writes `{answer, artifacts, metrics, status}` to DynamoDB `strata-tasks` before exiting (`0` on completion). System prompt rules: act step by step, prefer tools over guessing, stop when done, list every artifact link, if stuck twice stop and explain. |
| 3.2 | AG | `agent/tools/code_tools.py` (Strands `@tool`s): `run_shell`, `run_python`, `write_file`, `read_file`, `list_files`, scoped to an isolated per-task `/tmp/strata-work/<task_id>` directory inside the container with subprocess timeouts (e.g. 60 s). Truncate outputs to ~8,000 chars. |
| 3.3 | AG | **Step budget** (`agent/tools/budget.py`): shared decorator counting tool calls (max 25) and wall-clock deadline (max 8 min from start). On breach, returns `"LIMIT REACHED: finish now and report what you have."` |
| 3.4 | AG | `agent/tools/artifacts.py`: `save_artifact(path)` uploads a generated file to S3 `artifacts/{task_id}/{name}` and returns a 24 h presigned URL. `publish_site(dir_path)` uploads every file to `sites/{task_id}/...` with correct Content-Types and returns `https://<cloudfront>/sites/{task_id}/index.html`. |
| 3.5 | AG | `agent/Dockerfile` + `agent/requirements.txt` + `agent/buildspec.yml`: Playwright Python 3.12 base image (`mcr.microsoft.com/playwright/python`) with `strands-agents[openai]`, `boto3`, `openpyxl`, `pandas`, `matplotlib`. Built in **AWS CodeBuild** and pushed to **Amazon ECR** (no local Docker required). |
| 3.6 | AG | CDK additions (`StrataComputeStack` + CloudFront on `StrataCoreStack`): public-only VPC (2 public subnets, IGW, **zero NAT Gateways**), ECS Cluster `strata-cluster`, ECR repository `strata-agent`, CodeBuild project `strata-agent-build`, Fargate TaskDefinition (`1 vCPU / 2 GB` or `2 vCPU / 4 GB`, `assignPublicIp=ENABLED`), CloudFront distribution via Origin Access Control serving `sites/*`, Task IAM Role (`secretsmanager:GetSecretValue` on `strata/llm`, S3 read/write on artifacts bucket, DynamoDB read/write on `strata-tasks` + `strata-kv`). |
| 3.7 | BOTH | Build image via CodeBuild (`aws codebuild start-build` after "go") and run a smoke `aws ecs run-task` printing `2+2` and verifying `openpyxl` + Chromium launch and clean container exit (`exitCode = 0`). |
| 3.8 | BOTH | Run **S2** end to end via `ecs run-task`: prompt *"Build a one-page website for a university society called 'Cloud Club' with a title, short about text and a contact section. Publish it and give me the link."* |

**DONE WHEN:** the returned CloudFront URL opens in phone/browser and shows the page; the ECS task exits cleanly with `0` running tasks remaining; S2 is added to `eval/scenarios.yaml`.

**Pitfalls:** forgetting `assignPublicIp=ENABLED` on Fargate task (cannot reach Gemini API/S3/sites without NAT or public IP) · missing `strata/llm` read grant on task role · HTTP `429` rate limiting on Gemini free tier (use exponential backoff).

---

### PHASE 4: Step Functions workflow (Week 2, ~10 h)

| Step | Who | Action |
|---|---|---|
| 4.1 | AG | Lambda **`strata-starter`**: SQS trigger (batch size 1, `max_concurrency` 3). Calls `StartExecution` with **execution name = `task_id`** (Standard workflows treat same name + same input as idempotent, so SQS duplicates are safe). |
| 4.2 | AG | State machine **`strata-task-workflow`** (Standard), defined in CDK: `MarkRunning` (DynamoDB UpdateItem) → `RunAgent` (native `EcsRunTask` `IntegrationPattern.RUN_JOB` / `ecs:runTask.sync` passing `TASK_ID`, `CHAT_ID`, `PROMPT`, `HISTORY_JSON` as container env overrides; `TimeoutSeconds` ~600; **Retry only** on transient ECS/network errors, `MaxAttempts` 2; **Catch** all → `MarkFailed`) → `Notify` (Lambda) → `MarkDone`. `MarkFailed` also calls `Notify` with a friendly error + task id. |
| 4.3 | AG | Lambda **`strata-notify`**: reads task answer, artifact links, and metrics from `strata-tasks` DynamoDB row; sends answer (chunked ≤ 4096 chars) + artifact links; on failure sends a short apology + task id. Replaces `worker_v0`. |
| 4.4 | AG | `/status` shows the last task's state; add a per-chat **daily task cap** (DynamoDB atomic counter, default 30) and ECS/Lambda concurrency guards. |
| 4.5 | AG | Failure tests (each shown once, with evidence): success path; container raises/exits non-zero → `MarkFailed` + user message; forced Step Functions timeout; poison SQS message → DLQ; duplicate SQS delivery → one execution. |

**DONE WHEN:** S2 works from his phone through the full pipeline; Step Functions console shows the execution graph; `aws ecs list-tasks` shows `0` running tasks after completion; a deliberately failing task produces a clear Telegram error. `git tag v1-pipeline`.

**Pitfalls:** Express workflows are not allowed (Standard only) · set `TimeoutSeconds` on every task state · ensure Fargate task timeout (600 s) ≥ agent wall-clock limit (8 min) + startup overhead (~45 s).

---

### PHASE 5: Browser tools, Scenarios S1 and S3 (Week 3, ~16 h): **highest risk**

| Step | Who | Action |
|---|---|---|
| 5.1 | AG | Add `agent/tools/browser_tools.py` using local headless **Playwright + Chromium** inside the Fargate container: `open_url`, `page_text` (trimmed ~6,000 chars + interactive elements list with role, label, selector), `click`, `fill`, `press`, `wait_for`, `screenshot` (to S3), `extract_table`. One Playwright browser context per task, **always closed in `finally`**. |
| 5.2 | AG | Run S1 **10 times** (scripted) and record success, steps, time, tokens. Success = confirmation text seen *and* correct item bought. |
| 5.3 | BOTH | **Decision gate DG-5:** if custom Playwright tools + `gemini-3.5-flash-lite` succeed ≥ 7/10 → keep them. Otherwise evaluate prompt/DOM tuning or fallback ladder. |
| 5.4 | AG | Tune element extraction / prompts if needed and re-run 10-run S1 check. |
| 5.5 | AG | **S1 prompt:** *"Go to https://www.saucedemo.com, log in with standard_user / secret_sauce, find the cheapest item, add it to the cart, and check out using first name Test, last name Student, postal code 12345. Tell me the item you bought and the confirmation message."* Expected: Sauce Labs Onesie, `"Thank you for your order!"`. |
| 5.6 | AG | **S3 prompt:** *"On https://books.toscrape.com open the Travel category. Compare all books on page 1 by price and rating, build an Excel spreadsheet with a script (sorted by rating then price), and send it to me."* Uses preinstalled `openpyxl` and returns a presigned S3 link. |
| 5.7 | AG | **Reliability controls:** step cap 25; wall-clock 8 min; trim page text (~6,000 chars); one retry on navigation timeout; "if stuck twice, stop and report." |
| 5.8 | AG | **Cost control:** verify `0` ECS tasks remain running after runs (`aws ecs list-tasks --desired-status RUNNING`). |
| 5.9 | AG | Record the 10-run results for S1 and S3 in `eval/results/` and `DECISIONS.md`. |

**Fallback ladder if DG-5 still fails (ask the student before choosing):**
1. Improve prompts/tool output (shorter page text, cleaner element lists) and retest.
2. Try a stronger Gemini model (e.g. `gemini-2.5-flash` / `gemini-3-flash`) within free-tier quotas.
3. Reduce the browser claim to "one reliable browser scenario" and report honest numbers.
4. A deterministic Playwright script for the demo flow, **clearly disclosed** as scripted in the report.

**DONE WHEN:** S1 and S3 each have 10 recorded runs with success rate, and the DG-5 decision is logged. `git tag v2-browser`.

**Pitfalls:** page text too long for the model's attention · missing Chromium shared libs in slim Docker image (use `mcr.microsoft.com/playwright/python` base image) · agent loops on a popup (step cap catches it) · Gemini 15 RPM throttling (add backoff).

---

### PHASE 6: Scheduled task, Scenario S4 (Week 3, ~4 h)

| Step | Who | Action |
|---|---|---|
| 6.1 | AG | Add Telegram commands handled by `scheduler_cmds` (called from ingest): `/schedule HH:MM <prompt>`, `/schedules`, `/unschedule <id>`. Store in DynamoDB `strata-schedules` (pk `chat_id`, sk `schedule_id`). Times are **Asia/Karachi**. |
| 6.2 | AG | `/schedule` creates an **EventBridge Scheduler** schedule (`cron` expression, `ScheduleExpressionTimezone="Asia/Karachi"`) targeting `strata-tasks` SQS queue with `{chat_id, text, scheduled: true}`. IAM role allows `sqs:SendMessage`. `/unschedule` deletes it. |
| 6.3 | AG | Small agent tool `kv_get` / `kv_set` (DynamoDB table `strata-kv` per chat + key) so a task remembers values between runs. |
| 6.4 | BOTH | **S4 demo prompt:** `/schedule 08:00 Open https://books.toscrape.com, find the price of "A Light in the Attic", compare with the price you stored last time (kv key light_price), store the new price, and tell me whether it changed.` For live demo, schedule 2 minutes ahead. |

**DONE WHEN:** a schedule created from phone fires on time and delivers a result; `/schedules` lists it; `/unschedule` removes it.

---

### PHASE 7: Observability and cost tracking (Week 4, ~6 h)

| Step | Who | Action |
|---|---|---|
| 7.1 | AG | Per task, record in `strata-tasks`: duration, tool-call count, input/output tokens (from Strands metrics), Fargate runtime seconds, status, estimated cost. Emit CloudWatch **custom metrics** (namespace `Strata`: `TaskDuration`, `TaskSuccess`, `TaskCostUSD`, `ToolCalls`) via Embedded Metric Format logs from `strata-notify`. |
| 7.2 | YOU | **Unit prices:** check official `us-west-2` AWS Fargate pricing and Gemini Flash-Lite API pricing on the day; AG stores them in `infra/costs.yaml` with `last_checked`. |
| 7.3 | AG | `StrataObsStack`: CloudWatch dashboard (SQS depth + age, Step Functions started/succeeded/failed, Lambda/ECS errors and duration, custom metrics, estimated daily cost) and alarms (DLQ depth > 0, SFN failed > 0, Lambda errors) → SNS email. |
| 7.4 | AG | `/cost` command (admin chat only): today's estimated spend from DynamoDB. Reconcile against Billing/Cost Explorer after 1–2 days and note the difference in the report. |

**DONE WHEN:** dashboard shows live data from a real task, and one alarm is tested by forcing a failure.

---

### PHASE 8: CI/CD and IaC consolidation (Week 4, ~8 h)

| Step | Who | Action |
|---|---|---|
| 8.1 | AG | Consolidate all CDK stacks; `cdk synth` and `cdk diff` clean; unit tests run in CI. |
| 8.2 | BOTH | **Pipeline:** CodePipeline + CodeBuild from public GitHub repo `Waleed-Khalid-dev/strata`. **[YOU]** approves AWS CodeConnections in Console (`us-west-2`). Stages: Source → Build/Test (`pytest`, `cdk synth`, build & push `strata-agent` image to ECR) → Deploy (`cdk deploy`). Fallback: webhook-triggered CodeBuild project. |
| 8.3 | AG | Verify single-pipeline IaC rebuild: zero manual console steps needed for compute/container updates. |
| 8.4 | BOTH | Demonstrate: push a trivial change → pipeline builds image & deploys → screenshot of the run. |

**DONE WHEN:** push to `main` triggers a successful pipeline run; `cdk destroy` + `cdk deploy` rebuilds from scratch (re-running `set_webhook.py` afterward).

---

### PHASE 9: Evaluation (Week 4, ~6 h)

| Step | Who | Action |
|---|---|---|
| 9.1 | AG | `eval/run_eval.py`: for each scenario in `eval/scenarios.yaml`, run **N = 10** tasks via Step Functions, poll DynamoDB until finished, record: success, duration, tool calls, tokens, Fargate seconds, estimated cost, failure category. Output `eval/results/<date>_<scenario>.csv`. |
| 9.2 | AG | Summary table + charts (`matplotlib`) in `docs/`: success rate per scenario, p50/p95 duration, average cost per task, failure taxonomy. |
| 9.3 | BOTH | Reconcile unit prices and totals against Cost Explorer. Report real total spent and credits remaining. |
| 9.4 | AG | **Concurrency (within quotas):** check Service Quotas for Fargate & Lambda in `us-west-2`; run 5, then 10, then up to 20 simultaneous tasks (`max_concurrency` raised temporarily). Record queue wait, container cold start, failures, throttling, cost. |

**DONE WHEN:** result CSVs exist for S1–S4 with honest success rates and cost-per-task figures.

---

### PHASE 10: Stretch goals (only if Phases 0 to 9 are done and ≥ 3 working days remain)

| # | Stretch | Sketch |
|---|---|---|
| A | **Human takeover** | `request_human_help` tool uploads live page screenshot/HTML state to S3/CloudFront and pauses Step Functions via `.waitForTaskToken` (`Standard` only); a small web page lets the user submit action/resume, calling `SendTaskSuccess`. |
| B | **Concurrency to 20** | Extension of 9.4 with dashboard screenshot. |
| C | **Cognito multi-user** | Cognito-backed web sign-in linking users to Telegram chat IDs. |

---

### PHASE 11: Documentation, report and demo (last 3 to 4 days, ~8 h)

| Step | Who | Action |
|---|---|---|
| 11.1 | AG | `README.md`: architecture, setup, CI/CD, costs, teardown (no account IDs/secrets). |
| 11.2 | AG | Architecture diagram (`docs/architecture.png`, Mermaid/draw.io) matching Section 2. |
| 11.3 | AG | Report skeleton in `docs/report/` (including the real cloud-engineering trade-off: managed AgentCore quota hold vs ephemeral ECS Fargate sandboxes). |
| 11.4 | BOTH | **Demo script** (`docs/demo-script.md`), ≤ 5 min + backup video + pre-warm run 2 min before demo. |
| 11.5 | BOTH | **Teardown plan** (after grading): `cdk destroy`, empty/delete ECR repos, S3 buckets, log groups, secrets; confirm `$0` daily cost in Cost Explorer for 2 days. |

**DONE WHEN:** repo, diagram, report draft, demo script, and backup video exist.

---

## 8. Troubleshooting playbook

| Symptom | Likely cause | Check / fix |
|---|---|---|
| HTTP `429` calling Gemini API | Free-tier 15 RPM / 500 RPD limit | Exponential backoff in agent; pace eval runs |
| `AccessDeniedException` reading `strata/llm` | Task role missing `secretsmanager:GetSecretValue` | Grant `core.llm_secret.grant_read(task_role)` |
| Tool-call JSON truncated or invalid | `max_tokens` too low | `max_tokens ≥ 3000`, `temperature` 0 |
| Telegram webhook silent | Wrong URL, secret mismatch (403), no allowlist | `getWebhookInfo` → `last_error_message`; Lambda logs |
| Telegram sends duplicate updates | Webhook responded slowly or non-200 | Return 200 fast; dedupe on `update_id` |
| Fargate task cannot pull ECR or reach internet | Missing `assignPublicIp=ENABLED` or task execution role `ecr:*` | Verify public subnet + IGW + `assignPublicIp=ENABLED` |
| Chromium fails to launch in container | Missing OS shared libraries (`libnss3`, etc.) | Use official `mcr.microsoft.com/playwright/python` base image |
| Agent never finishes | No step cap or popup loop | Step budget (25) + wall-clock limit (8 min) + SFN `TimeoutSeconds` |
| Costs rising with no tasks | Orphaned Fargate tasks | Check `aws ecs list-tasks` (`RUNNING`) and Cost Explorer |
| `cdk deploy` rollback | IAM/quotas/name collision | Read CloudFormation events; fix the failing resource |

**Debugging protocol (when the student says `stuck`):** (1) ask which step ID and exact error text; (2) read the relevant log group; (3) reproduce the smallest failing case; (4) one hypothesis, one change, one retest; (5) log the lesson in `DECISIONS.md`.

---

## 9. Cut line (what to drop first if time runs short)

Drop in this order, telling the student each time: (1) concurrency test beyond 5 tasks → (2) Cognito → (3) human takeover → (4) CI/CD reduced to a simple CodeBuild deploy → (5) S4 scheduled task reduced to a fixed schedule → (6) S3 reduced to CSV output. **Never drop:** the working pipeline (Phases 2 to 4), S2, at least one browser scenario, honest evaluation, cost figures, the report.

---

## Appendix A: `AGENTS.md` (at repo root)

```markdown
# Strata: agent instructions
- The source of truth is ROADMAP.md. Follow section 0 (working agreement). Update PROGRESS.md after every step.
- Python 3.12, AWS CDK (Python), region us-west-2, resource prefix `strata-`, AWS profile `strata`.
- Public GitHub repo: never commit `.bedrock_agentcore.yaml`, AWS Account IDs, runtime ARNs, or secrets.
- Terminal commands that create/change/delete AWS resources require explicit user approval. Never create NAT Gateways or always-on EC2/Fargate services.
- Never print, request or commit secrets (bot token, access keys). Secrets live in AWS Secrets Manager.
- Verify AWS APIs/CLI flags/CDK constructs in current docs before use; log deviations in DECISIONS.md.
- Every step ends with an acceptance test and evidence. Commit after each step: `phaseN.step: message`.
- Always close Playwright browsers/pages in `finally` and ensure ephemeral Fargate tasks exit cleanly on completion or timeout.
- Tests: `pytest`; infra check: `cdk synth`.
```

## Appendix B: `PROGRESS.md` and `DECISIONS.md` templates

```markdown
# PROGRESS
Current: Phase N, step N.M
- [ ] P0 Workstation  - [ ] P1 Gates  - [ ] P2 Chat loop  - [ ] P3 Fargate Agent+S2
- [ ] P4 Workflow  - [ ] P5 Browser (S1 __/10, S3 __/10)  - [ ] P6 S4  - [ ] P7 Observability
- [ ] P8 CI/CD  - [ ] P9 Evaluation  - [ ] P11 Docs/Demo  - [ ] P10 Stretch (A B C)
Hours spent per phase: ...
Blockers: ...
```

```markdown
# DECISIONS
| Date | Step | Decision / deviation from ROADMAP | Reason | Evidence |
```

## Appendix C: API shapes (re-verify against current docs before use)

```python
# Local Playwright inside ephemeral Fargate task (always closed in finally)
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    try:
        page = browser.new_page()
        page.goto("https://www.saucedemo.com", timeout=30000)
    finally:
        browser.close()
```

```python
# Strands Agent on Google Gemini 3.5 Flash-Lite (OpenAI-compatible endpoint)
from strands import Agent
from strands.models.openai import OpenAIModel

model = OpenAIModel(
    client_args={
        "api_key": api_key,
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
    },
    model_id="gemini-3.5-flash-lite",
    params={"temperature": 0, "max_tokens": 3000},
)
agent = Agent(model=model, system_prompt=..., tools=[...])
result = agent(prompt)
```

## Appendix D: Source pages to consult (check for newer versions)

- AWS Step Functions ECS integration: `arn:aws:states:::ecs:runTask.sync` (`aws_cdk.aws_stepfunctions_tasks.EcsRunTask` + `EcsFargateLaunchTarget`).
- Google Gemini API: `gemini-3.5-flash-lite` model docs & OpenAI-compatibility endpoint (`ai.google.dev/gemini-api/docs/openai`).
- Strands Agents SDK: `OpenAIModel` (`strands-agents[openai]`), `@tool` decorator, agent metrics.
- AWS CodeBuild & Amazon ECR: Docker buildspec for Playwright Python images.
- Telegram Bot API: `setWebhook` (`secret_token`), `getWebhookInfo`, 4096-character limit.

*End of roadmap.*
