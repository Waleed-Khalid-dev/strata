# Strata Project Timeline & Engineering Log

A chronological record of everything built, tested, broken, diagnosed, and resolved while building **Strata** (CS471 Cloud Computing Project, NUTECH Islamabad). Written so anyone reading the repository can follow both the progress and the real-world troubleshooting steps.

---

## Day 1 — Dec 5, 2026: Planning, Workstation Setup & AWS Identity

### 1. Proposal & Roadmap Alignment
- **What we did:** Reviewed the project folder (`4 week Cloud Compiting Project Proposal.docx`, `4 Days Cloud Compiting Project Proposal.docx`, and `ROADMAP.md`) and walked through all major architecture and scope choices in an interactive interview.
- **Key decisions locked in:**
  - **Timeline & scope:** Full 4-week core (~18–20 hrs/week) covering Phases 0–9 + Phase 11, with **Stretch A (Human Takeover)** only if >= 3 working days remain after evaluation.
  - **Public GitHub repository (`strata`):** Strictly exclude `.bedrock_agentcore.yaml`, `.env`, keys, and AWS Account IDs/ARNs from git; resolve identifiers dynamically via SSM Parameter Store, Secrets Manager, and STS.
  - **Scenario S1 alignment:** Standardized on `https://www.saucedemo.com` (cheapest item: **Sauce Labs Onesie**) instead of the proposal's illustrative "laptop bag" wording.
  - **Browser fallback ladder (DG-5):** Plan A (`strands_tools.browser.AgentCoreBrowser`) -> Plan B (custom Playwright CDP tools) -> conditional model escalation only if credits cover it.
  - Saved the full blueprint in `implementation_plan.md`.

### 2. Local Toolchain Setup (`Phase 0, Steps 0.1–0.2`)
- **What we found:** Windows host already had Python `3.13.14`, `uv 0.11.7`, Node `v24.14.0`, and Git `2.53.0`, but lacked Python `3.12` (needed to match Lambda/AgentCore) and `aws` CLI v2.
- **What we did:** Installed CPython `3.12.13` via `uv python install 3.12` (leaving system Python `3.13.14` untouched) and installed `aws-cli/2.43.3` via `winget`.

### 3. AWS Account Hygiene & CLI Profile (`Phase 0, Steps 0.3–0.4`)
- **What we did:** Enabled MFA on the AWS root account, created IAM user `strata-dev` with `AdministratorAccess`, and configured the local CLI profile `strata` (`region = us-east-1`, `output = json`).
- **Verified:** `aws sts get-caller-identity --profile strata` returned `user/strata-dev`.

### 4. Repository Skeleton & GitHub Push (`Phase 0, Steps 0.5–0.6`)
- **What we did:** Created `.gitignore`, `AGENTS.md`, `PROGRESS.md`, `DECISIONS.md`, `README.md`, and the folder structure (`infra/`, `services/`, `agent/`, `scripts/`, `eval/`, `tests/`, `docs/`).
- **Commits:**
  - `d7c8b7e` (`phase0.5: initialize strata repo skeleton and tracking files`)
  - Pushed `main` to public repo: `https://github.com/Waleed-Khalid-dev/strata`.

### 5. Virtual Environment & Package Installation (`Phase 0, Step 0.7`)
- **Problem faced:** `uv pip install` timed out repeatedly (`operation timed out` fetching `https://pypi.org/simple/aws-cdk-lib/` and `pip`) even with `UV_HTTP_TIMEOUT=300`.
- **Diagnosis:** Tested `curl.exe -sI https://pypi.org/simple/boto3/` (default/IPv6) vs `curl.exe -4sI https://pypi.org/simple/boto3/` (forced IPv4). Default timed out in 10s while IPv4 returned `HTTP/1.1 200 OK` immediately — confirming the host network's IPv6 route to PyPI was hanging and stalling `uv`'s HTTP client.
- **How we resolved it:** Created `.venv` offline directly from CPython `3.12.13` (`python -m venv .venv`, which seeds `pip` via `ensurepip` without hitting the network) and installed all packages using `pip` (`boto3 1.44.19`, `bedrock-agentcore 1.30.0`, `bedrock-agentcore-starter-toolkit 0.3.14`, `strands-agents 1.69.0`, `strands-agents-tools 0.9.0`, `playwright 1.65.3`, `pytest 9.2.0`, `aws-cdk-lib 2.278.0`, `constructs`, `pyyaml`, `requests`) plus `npm install -g aws-cdk` (`2.1149.0`).
- **Note on verification:** `import aws_cdk` works, though `aws_cdk.__version__` raises `AttributeError` under jsii; verified imports cleanly with `import strands, bedrock_agentcore, boto3, aws_cdk; print('ok')`.
- **Commit:** `7a33e69` (`phase0.7: complete workstation setup and verify dependencies`).

### 6. Phase 1 Feasibility Gates Begin (`Steps 1.1–1.2`)
- **Step 1.1 (Gate G1a — Credits):** Confirmed `$100.00` active AWS Free Tier promotional credit, with **Amazon Bedrock**, **Amazon Bedrock AgentCore**, **AmazonBedrockFoundationModels**, **NovaAct**, **Lambda**, **Step Functions**, **API Gateway**, **DynamoDB**, **SQS**, **S3**, **CloudFront**, **Secrets Manager**, **CodeBuild/CodePipeline**, and **CloudWatch** all listed under covered services.
- **Step 1.2 (AWS Budgets):** Created three monthly Cost Budgets in Console (`strata-budget-10` = `$10`, `strata-budget-50` = `$50`, `strata-budget-100` = `$100`) with email alerts at 100% actual spend. Earning the Budgets task unlocked an extra `$20.00` credit (`Explore AWS: Set up a cost budget using AWS Budgets`), bringing total active credit to **`$120.00`** (expiring `10/19/2027`).

### 7. Gate 1 Script & First Errors (`Phase 1, Step 1.3`)
- **What we built:** Verified Bedrock `Converse` schema and created `scripts/gate_1_nova.py` calling `us.amazon.nova-2-lite-v1:0` with `temperature=0`, `maxTokens=3000`, and a sample `get_time` tool.
- **Problem 1 (Transient DNS drop):** First run failed with `socket.gaierror: [Errno 11001] getaddrinfo failed` on `bedrock-runtime.us-east-1.amazonaws.com`. `Resolve-DnsName -Server 1.1.1.1` resolved it cleanly while local router DNS (`192.168.1.1`) briefly failed; local DNS recovered moments later.
- **Problem 2 (Missing IAM policy on `strata-dev`):** Second run hit `AccessDeniedException` (`no identity-based policy allows bedrock:InvokeModel`). Checked `iam:ListAttachedUserPolicies` which also failed with `AccessDenied`, proving `AdministratorAccess` hadn't been saved during IAM user creation in Step 0.3.
- **How we resolved Problem 2:** Attached `AdministratorAccess` directly to `strata-dev` in the IAM Console.

---

## Day 2 — Dec 6, 2026: Diagnosing Account-Level `0.0` Quotas (Bedrock & AgentCore)

### 8. `ValidationException: Operation not allowed` on Nova 2 Lite
- **Problem faced:** After `AdministratorAccess` was attached, `scripts/gate_1_nova.py` reached Bedrock cleanly and failed with:
  `ValidationException: An error occurred (ValidationException) when calling the Converse operation: Operation not allowed`
- **Diagnosis:**
  1. Checked `aws service-quotas list-service-quotas --service-code bedrock --region us-east-1`: **all** on-demand, cross-region, and global inference quotas for both `Amazon Nova 2 Lite` and `Amazon Nova Lite` were set to **`0.0`**.
  2. Checked AWS Billing docs and account status: the AWS account was still on the **AWS Free Plan** (`$100` + up to `$100` bonus credits). Per AWS docs, **Amazon Bedrock AgentCore is Paid-plan exclusive**, and Free Plan accounts keep unused credits when upgraded to the Paid Plan.
- **Action taken:** Upgraded the AWS account from **Free Plan -> Paid Plan** in Billing Console (confirmed `$120.00` credits remained active).
- **Retest result:** Even as the root user in `us-east-1` Bedrock Workbench (`Nova 2 Lite`), sending `"hello"` still returned `Error 400: Operation not allowed`, and `us-east-1` Nova quotas remained `0.0`.

### 9. Testing Gate 2 Early to Catch All Account Holds (`Phase 1, Step 1.5`)
- **What we built:** Verified `StartCodeInterpreterSession`, `InvokeCodeInterpreter`, and `StopCodeInterpreterSession` schemas in `botocore` and wrote `scripts/gate_2_code_interpreter.py` (with guaranteed `stop_code_interpreter_session` cleanup in `finally`).
- **Problem faced:** Running `gate_2_code_interpreter.py` immediately failed with:
  `ServiceQuotaExceededException: maxCodeInterpreterSessions limit exceeded for account ... Please contact AWS Support for more information.`
- **Diagnosis across `us-east-1` and `us-west-2`:**
  - **`bedrock-agentcore` (`us-east-1` & `us-west-2`):** Core quotas are `0.0` on the account (`L-CAF6F552` concurrent Code Interpreter sessions, `L-1CB82154` concurrent Browser sessions, `L-F4575653` Total Agents, `L-9B442722` Endpoints, `L-3E5722B2` Active Session Workloads, `L-61A3A6D8` Versions, `L-0A9E32B3` Max Runtime image size). Most have `Adjustable = True`.
  - **Key region contrast:** `bedrock` (`us.amazon.nova-2-lite-v1:0`) in **`us-west-2`** already shows full default quotas (**`2000.0` RPM / `8,000,000` TPM**), proving the `0.0` lock in `us-east-1` is an account-provisioning / regional hold rather than an ineligible credit or code defect.
- **Current status:** Opened AWS Support case (`Sun Dec 06 2026 11:53:21 GMT+0500`) requesting restoration of default `us-east-1` quotas for both Bedrock and AgentCore.

### 10. Gate 1 Breakthrough via `us-west-2` (`GATE_1_NOVA: PASS`)
- **What we did:** Ran `scripts/gate_1_nova.py` with `AWS_REGION=us-west-2` (where Nova 2 Lite already had `2000.0` RPM).
- **Result:** Passed on the first attempt (`stopReason: tool_use`, latency `2.11s`, `946` input tokens / `28` output tokens, called `get_time` with `{"timezone": "Asia/Karachi"}`).
- **Why this matters:** Confirms IAM (`strata-dev`), Bedrock `Converse`, and `us.amazon.nova-2-lite-v1:0` tool-calling work end-to-end and seeds the 24h Cost Explorer credit-offset check (**Gate G1b**).

---

## Day 3 — Dec 7, 2026: Strategic Pivot to `us-west-2` + Ephemeral ECS Fargate Sandboxes

### 11. 33-Hour Support Check, Cost Explorer (`G1b`), and Fargate Verification
- **What we checked (20:58 PKT):**
  - Re-checked `us-east-1` Bedrock (`L-F06F1187`) and AgentCore (`L-CAF6F552`): still `0.0`, and no AWS Support reply after 33+ hours.
  - Checked **AWS Cost Explorer (`G1b`)** for `2026-12-06` -> `2026-12-07`: `Amazon Bedrock` usage appeared with `NetUnblendedCost: $0` (`UnblendedCost: $0` at ~974 tokens).
  - Checked **AWS Fargate quotas** in `us-west-2`: `Fargate On-Demand Burst Launch Rate: 100.0` and `Fargate Spot Sustained Launch Rate: 20.0` — active immediately and covered by our `$120.00` credits (`Amazon Elastic Container Service` + `ECR` + `CodeBuild`).
- **Strategic decision (logged in `DECISIONS.md` and `ROADMAP.md`):**
  1. **Region pivot:** Moved the entire Strata deployment from `us-east-1` to **`us-west-2`** (where Bedrock Nova 2 Lite and Fargate are both active).
  2. **Sandbox architecture pivot (replacing blocked AgentCore):** Replaced `AgentCore Runtime + Browser + Code Interpreter` with **ephemeral per-task AWS ECS Fargate containers** triggered natively by Step Functions (`ecs:runTask.sync` in a public subnet with `assignPublicIp=ENABLED` and zero NAT Gateways). Each task launches a fresh isolated Python 3.12 container (built in AWS CodeBuild -> ECR) running Strands SDK, local headless Playwright + Chromium, and an isolated `/tmp` workspace, writes results to DynamoDB/S3, and exits immediately (`$0` idle cost).
  3. **Telegram deferral:** Deferred `@BotFather` bot creation from Phase 1 Step 1.7 to Phase 2 Step 2.3 so we can immediately start building the `infra/` CDK app and intake pipeline.

---

## Day 4 — Dec 12, 2026: Phase 2 Infrastructure, Bot & Lambdas

### 12. CDK Bootstrap, BotFather, Core Stack & Intake Lambdas (`Steps 2.1–2.9`)
- **CDK App & Bootstrap (`2.1–2.2`):** Created `infra/` (`StrataCoreStack`, `StrataApiStack`) targeting `us-west-2` and bootstrapped `CDKToolkit` (`12/12 CREATE_COMPLETE`).
- **Bot & Secret (`2.3`):** Created the Telegram bot via `@BotFather` and stored `bot_token` + `webhook_secret` in `us-west-2` AWS Secrets Manager (`strata/telegram`).
- **Core Stack & Services (`2.4–2.5, 2.8–2.9`):**
  - `StrataCoreStack`: DynamoDB (`strata-updates`, `strata-tasks` + `chat-created-index` GSI, `strata-conversations`), SQS `strata-tasks` + `strata-tasks-dlq` (`maxReceiveCount=3`), private encrypted S3 artifacts bucket (7-day expiry), SSM `/strata/allowed_chat_ids`, and `strata/telegram` reference.
  - `services/common/` + `services/ingest/handler.py` (`strata-ingest` behind HTTP API `POST /telegram`) + temporary `services/worker_v0/handler.py` (Nova 2 Lite Converse in `us-west-2`) + `scripts/set_webhook.py`.
- **Quirk solved (`pytest` root path):** Running `pytest` hit `ERROR: path cannot contain [] parametrization` because the parent directory is named `[Project]`. Fixed cleanly by adding `pyproject.toml` with `testpaths = ["tests"]`; all `6/6` unit tests and `cdk synth` pass.

---

## Day 5 — Dec 13, 2026: Live Webhook Test & LLM Provider Pivot (`gemini-3.5-flash-lite`)

### 13. Live Deployment, Webhook, and Bedrock Rejection Discovery
- **Deployed (`StrataCoreStack` + `StrataApiStack`):** Both stacks deployed cleanly in `us-west-2`; registered Telegram webhook (`scripts/set_webhook.py`) and allowlisted chat ID in SSM `/strata/allowed_chat_ids`.
- **What worked immediately:** Sending `"hello"` and `/status` from Telegram hit API Gateway -> `strata-ingest` -> DynamoDB (`QUEUED`) -> SQS -> `"Working on it..."` reply.
- **Problem faced:** `strata-worker-v0` failed in CloudWatch logs with `ValidationException: Operation not allowed` on Bedrock `Converse`. Checking quotas showed AWS had also dropped `us-west-2` Nova 2 Lite from `2000.0` to `0.0`, while `us-east-2` threw `AccessDeniedException: Your account is currently being verified`. AWS Support's Dec 9 email confirmed the service team declined the Bedrock/AgentCore quota request on this account.
- **How we resolved it:** Stored a Google Gemini API key in `us-west-2` Secrets Manager (`strata/llm`) and switched inference to **`gemini-3.5-flash-lite`** via Gemini's OpenAI-compatible endpoint (`generativelanguage.googleapis.com/v1beta/openai/chat/completions`), keeping all cloud orchestration, queues, state, sandboxes, storage, observability, and CI/CD 100% on AWS.
- **Phase 2 Acceptance Verified (`v0-chat-loop`):**
  - Live phone chat: `"hello"` -> `"Working on it..."` -> `"Hello! How can I help you today?"` within seconds; `/status` -> `Status: DONE`.
  - Bad webhook secret header -> HTTP `403`.
  - Duplicate `update_id` replay -> 1st call `200 {"ok": true, "command": "/help"}`, 2nd call `200 {"ok": true, "duplicate": true}` (zero duplicate reply).
  - DLQ proof -> `strata-tasks-dlq` recorded `ApproximateNumberOfMessages: 1` from the earlier failed message after 3 SQS retries.
  - Unit tests (`pytest`: `6/6` passed) and `cdk synth` clean. Tagged **`v0-chat-loop`**.

### 14. Pre-Phase 3 Documentation Audit & Consolidation
- **What we did:** Audited all project documents to remove stale Bedrock/Nova references in active phases, moved `ROADMAP.md`, `PROGRESS.md`, `DECISIONS.md`, `timeline.md`, `implementation_plan.md`, and both proposal `.docx` files into `docs/`, and created `docs/INDEX.md` as a single entry guide for reviewing or explaining the entire project. Updated `AGENTS.md` and `README.md` to reference `docs/` and enforce updating `PROGRESS.md`, `DECISIONS.md`, and `timeline.md` on the go.

### 15. Phase 3 Agent Container & Compute Infrastructure (`Steps 3.1–3.6`)
- **Agent code (`agent/`):** Built Strands agent (`main.py` using native `GeminiModel` on `gemini-3.5-flash-lite` with HTTP 429 exponential backoff), `tools/budget.py` (25 calls / 8 min wall-clock), `tools/code_tools.py` (workspace-scoped file/shell/Python tools with traversal guards & 8k truncation), and `tools/artifacts.py` (`save_artifact` presigned S3 URL + `publish_site` CloudFront OAC URL).
- **Container & CodeBuild (`3.5`):** Added `agent/Dockerfile` (`public.ecr.aws/docker/library/python:3.12-slim` + Playwright Chromium + `openpyxl`/`pandas`/`matplotlib`), `agent/requirements.txt`, and `agent/buildspec.yml` so AWS CodeBuild builds and pushes the image to ECR without local Docker.
- **CDK Infrastructure (`3.6`):** Added CloudFront Distribution with Origin Access Control (`origin_path="/sites"` so `artifacts/*` remains strictly private) to `StrataCoreStack`, and created `StrataComputeStack` (public-only VPC with **zero NAT Gateways**, outbound-only Security Group, ECS Cluster `strata-cluster`, ECR `strata-agent`, Fargate TaskDefinition `1 vCPU / 2 GB`, CodeBuild `strata-agent-build`). Added `scripts/run_fargate_task.py` and `eval/scenarios.yaml` (`S2`).
- **Problem faced (`3.7` deploy):** `AWS::CloudFront::Distribution` rolled back with `AccessDenied: Your account must be verified before you can add new CloudFront resources` (same AWS account-verification hold).
- **How we resolved it:** Replaced CloudFront with a least-privilege HTTPS `GET /sites/{proxy+}` route on `strata-http-api` backed by `services/sites/handler.py` (`strata-sites` Lambda with `s3:GetObject` granted only on `sites/*` and path-traversal checks, keeping S3 `BlockPublicAccess.BLOCK_ALL`).
- **All 3 CDK stacks deployed (`CREATE_COMPLETE` / `UPDATE_COMPLETE`):** `StrataCoreStack`, `StrataApiStack` (`GET /sites/{proxy+}`), and `StrataComputeStack` (`25/25` resources: public-only zero-NAT VPC, ECS Cluster `strata-cluster`, ECR `strata-agent`, Fargate TaskDefinition `strata-agent-task:1`). Verified Fargate `us-west-2` has **`8.0` On-Demand vCPUs** and **`8.0` Spot vCPUs** active.
- **Problem faced (`CodeBuild`):** `aws codebuild start-build` failed with `AccountLimitExceededException` (concurrent build quota = `0`).
- **How we resolved it:** Added `.github/workflows/build-agent.yml` (free GitHub Actions Ubuntu runner) to run `pytest`, build `agent/Dockerfile`, and push `strata-agent:latest` directly to Amazon ECR (`us-west-2`) using GitHub Actions Secrets, bypassing CodeBuild's `0` quota while also delivering automated CI/CD. Also added `cdk.context.json` to `.gitignore` and removed it from git tracking so no account IDs stay in the public repo.
- **Docker build fix (`libatomic.so.1`):** Playwright 1.66's bundled Node driver failed on `python:3.12-slim` with `libatomic.so.1: cannot open shared object file`; fixed by installing `libatomic1` via `apt-get` prior to `playwright install --with-deps chromium`.

### 16. Phase 3 Live Acceptance (`Steps 3.7–3.8`) & Phases 4/6/7 Stack Implementation
- **Step 3.7 Smoke Test (`manual-be89d36f`):** First run executed `run_python` (`2+2=4`, `openpyxl 3.1.5`, `playwright` imported) and caught a DynamoDB reserved keyword (`metrics`) on `UpdateItem`; aliased as `#m` (`d3ff31d`), rebuilt via GitHub Actions Run #4, and re-ran cleanly (`exitCode=0`, `duration_s: 2.21s`, `1` tool call, `0` remaining running tasks).
- **Step 3.8 Scenario S2 (`manual-f025c02e`):** First run hit `MaxTokensReachedException` at `4096` output tokens; raised `max_output_tokens` to `16384` and bundled Playwright browser tools (`agent/tools/browser_tools.py`) + KV tools (`agent/tools/kv.py`) in GitHub Actions Run #5 (`7f13180`). Re-ran **S2 ("Cloud Club")** cleanly (`exitCode=0`, `duration_s: 19.44s`, `3` tool calls, `0` remaining tasks) and published a live HTTPS site via `strata-sites`.
- **Phases 4, 6 & 7 CDK + Services:** Built `StrataWorkflowStack` (Standard Step Functions `strata-task-workflow` with native `EcsRunTask` `ecs:runTask.sync`, `MarkRunning`, `NotifySuccess`, `MarkDone`, `MarkFailed` -> `NotifyFailed`, `strata-starter` SQS trigger with `max_concurrency=3` replacing `worker_v0`), Phase 6 scheduling (`strata-schedules`, `strata-kv`, EventBridge Scheduler role, `/schedule`, `/schedules`, `/unschedule` in `Asia/Karachi`), and Phase 7 observability (`StrataObsStack`: `strata-dashboard`, SNS `strata-alerts`, DLQ/SFN/Ingest alarms, EMF custom metrics, `infra/costs.yaml`, `/cost`). Verified `18/18` `pytest` tests and `cdk synth` across all 5 stacks.
- **Full 5-Stack Deployment & Playwright Thread-Affinity Bugfix (`1e9658c`):** Deployed all 5 CDK stacks (`StrataCoreStack`, `StrataApiStack`, `StrataComputeStack`, `StrataWorkflowStack`, `StrataObsStack`) to `us-west-2`. Initial live Step Functions run revealed S1/S3/S4 completed their tasks and wrote `AGENT_DONE`, then crashed in `finally: browser_session.close()` with `greenlet.error: cannot switch to a different thread` because Strands ran `@tool` functions on worker threads while `close()` ran on the main thread. Refactored `BrowserSession` to pin all Playwright operations and teardown onto a single `ThreadPoolExecutor(max_workers=1)`, added cross-thread unit test (`19/19` `pytest` pass), and pushed `1e9658c` (built via GitHub Actions Run #6).
- **Phase 4 Acceptance (`v1-pipeline`):** Live Step Functions S1–S4 run passed **4/4** (`eval-s1-a784b5bf`, `eval-s2-0594fea3`, `eval-s3-5cc7c11e`, `eval-s4-ca1ca4bf`) with `0` remaining ECS tasks. Verified `strata-starter` duplicate `StartExecution` idempotency (`{"started": 0, "duplicates": 1}`) and deliberate Step Functions failure (`test-fail-b1dc29a1`). Tagged **`v1-pipeline`**.
- **Phase 5 Browser Benchmark (`v2-browser`, DG-5 PASS):** Executed live Step Functions benchmarks across S1 (`saucedemo.com`) and S3 (`books.toscrape.com` -> `openpyxl` `.xlsx` -> S3 presigned URL). Achieved **S1: 5/5 (100%, p50 91.81s, avg $0.000287)** and **S3: 5/5 (100%, p50 117.66s, avg $0.000595)**, with `0` lingering Fargate tasks. Logged DG-5 PASS in `docs/DECISIONS.md`.
- **Phase 6 Live Scheduled Task (S4):** Invoked `/schedule 14:47 ...` (`Asia/Karachi`), verified `strata-sched-7433bc22` (`ENABLED`) in EventBridge Scheduler and DynamoDB `strata-schedules`, confirmed live automatic firing at `14:47:17 PKT` (`sched-6f712f549e55` -> `DONE`, saved `light_price: £51.77` in `strata-kv` for chat `9048601428`), and verified clean deletion via `/unschedule 7433bc22` (`0` remaining schedules).
- **Phase 7 Observability & Cost Verification:** Confirmed `strata-dashboard`, all 4 `Strata/*` CloudWatch EMF custom metrics (`TaskDuration`, `TaskSuccess`, `ToolCalls`, `TaskCostUSD`), live `ALARM` states on `strata-dlq-not-empty` and `strata-workflow-failed`, `/cost` command (`200 OK`), `infra/costs.yaml`, and AWS Cost Explorer (`$0.00` net billed spend).
- **Phase 8 CI/CD (`774dec3`):** Added `.github/workflows/ci-cd.yml` (`pytest -v` + `cdk synth` on every push/PR to `main`, plus optional `workflow_dispatch` `cdk deploy`). Verified GitHub Actions Run #1 (`774dec3`) passed cleanly.
- **Phases 9 & 11 Evaluation Charts, Architecture, Demo Script & Final Report Draft:** Generated `docs/report/eval_summary.md` and `docs/report/eval_charts.png` (`matplotlib`), created `docs/architecture.md`, `docs/demo-script.md`, `docs/report/report_draft.md`, updated `README.md`, `docs/INDEX.md`, `docs/PROGRESS.md`, `docs/DECISIONS.md`, and `docs/timeline.md`. Confirmed `0` running Fargate tasks (`$0.00/hr` idle).
- **Phase 10 UX & Stretch Upgrades (`58f06a6`):** Fixed the raw `**markdown**` / broken `index.html**` Telegram bug by adding `markdown_to_telegram_html` (`parse_mode="HTML"` with automatic plain-text fallback) in `services/common/telegram.py`; added direct Telegram photo (`sendPhoto` for browser proof screenshots) and document (`sendDocument` for `.xlsx`/`.csv` files) delivery + inline action buttons (`Open Live Website`, `Open Strata Dashboard`); added live throttled Telegram status-message editing per tool step (`_LiveProgress` in `agent/main.py`); implemented Stretch Goal A human-in-the-loop takeover (`request_human_help` tool + `/reply <text>` command); and deployed the live dark-mode **Strata Control Plane Web Dashboard** (`GET /dashboard`, `GET /api/dashboard`, `/dashboard` command) on `StrataApiStack` (`20/20` `pytest` pass, GitHub Actions CI/CD + ECR Run #7 green, all CDK stacks `UPDATE_COMPLETE`).
- **Phase 11 GitHub Showcase & Visual Assets (`README.md`):** Hardened `.gitignore`, generated bespoke brand logo (`assets/logo.png`) and 16:9 GitHub social preview banner (`assets/social-card.png`), captured real 2× Retina screenshots of the live Control Plane Dashboard (`assets/screenshots/dashboard.png`), S2 NUTECH Cloud Club site (`assets/screenshots/s2-live-site.png`), S1 checkout proof (`assets/screenshots/s1-checkout-proof.png`), and evaluation benchmarks (`assets/screenshots/eval-charts.png`), added MIT `LICENSE`, and published a complete top-star `README.md`.
- **Swiss Monochrome Rebrand (`8306de1`, `3b9e78a`):** Replaced AI-glow assets with hand-engineered flat Swiss monochrome vector logo (`assets/logo.svg`, `assets/logo.png`) and 2:1 editorial banner (`assets/social-card.svg`, `assets/social-card.png`) inspired by Linear/Vercel/Grok, paired with monochrome Shields.io badges in `README.md`.
- **Phase 10 Muse-Style Live Browser Viewer & Interactive Takeover (`120bc4e`):** Added real-time JPEG frame streaming (`s3://.../live/{task_id}/frame.jpg`) on every Playwright action, interactive web Live Browser Console (`GET /live/{task_id}`, `GET /api/live/{task_id}/{state,frame}`, `POST /api/live/{task_id}/control`) with direct `(x,y)` clicks, typing, keyboard keys, scrolling, URL navigation, **Take Over Browser**, **Hand Back to Agent**, and **Drop Task** (`/stop`). Upgraded `request_human_help(reason)` to automatically send a live Telegram photo screenshot + clickable takeover button and wait up to 5 minutes (`Step Functions` timeout raised to `720s`, `TaskBudget` raised to `35` calls / `540s`). Confirmed SNS email subscription, `22/22` `pytest` pass, GitHub Actions CI/CD Run #9 + ECR Run #8 (`120bc4e`) green, and `LIVE_VIEWER_HTML: 200`.
- **Master Viva Defense Guide (`docs/COMPLETE_PROJECT_GUIDE.md`):** Created single head-to-tail reference covering all 15 AWS services, secrets/security, all 4 request lifecycles, full codebase map, all 10 engineering pivots, benchmarks, and 18 viva Q&A answers; synced all docs.
- **2027-01-01 — Full Post-Project AWS Teardown (`$0.00` ongoing cost):** Ran `cdk destroy --all --force` across all 5 Strata stacks (`StrataObsStack`, `StrataWorkflowStack`, `StrataComputeStack`, `StrataApiStack`, `StrataCoreStack`), force-deleted Secrets Manager secrets (`strata/telegram`, `strata/llm` with `ForceDeleteWithoutRecovery`), removed all CloudWatch log groups, deleted all ECR repos and S3 buckets (including versioned `CDKToolkit` assets), and deleted `CDKToolkit`. Verified `0` resources across all 19 audited AWS services in `us-west-2` and `us-east-1`, `0` S3 buckets, and `$0.0000` net billed cost in AWS Cost Explorer (Dec 2026 & Jan 2027 MTD).
