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

**What:** Strata lets a user send a plain-language task from Telegram. An AI agent (Amazon Nova 2 Lite on Bedrock, orchestrated with the Strands Agents SDK, hosted on AgentCore Runtime) completes it by using a managed cloud **browser** and a managed **code/terminal sandbox**, then sends back the result. Sessions are isolated per task and closed when done.

**Core scenarios (must work, weeks 2 to 3):**

| ID | Scenario | Tools used |
|---|---|---|
| S1 | **Web shopping** on a practice store: find the cheapest item, add to cart, test checkout | Browser |
| S2 | **Build and publish**: build a one-page website and return a public link | Code sandbox, S3, CloudFront |
| S3 | **Cross-tool research**: compare products on a catalog page, build a spreadsheet by script, send the file | Browser, code sandbox, S3 |
| S4 | **Scheduled task**: check a price every morning and message if changed | EventBridge Scheduler, all tools |

**Stretch (only if core is done and measured):** human takeover of the live browser; concurrency test (up to 20 tasks, within quotas); Cognito multi-user accounts; Fargate-hosted web server.

**Success criteria for the course:** deployed system; code and IaC in GitHub; architecture diagram; final report with **measured** success rate, latency and cost per task; live demo.

**Constraints:** about **$160** AWS credit (not yet confirmed to cover Bedrock/AgentCore: see Gate G1); 4 weeks; solo student; region **us-east-1**.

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
                                                     │ 2 RunAgent ──► Lambda strata-run-agent
                                                     │                    │ InvokeAgentRuntime
                                                     │                    ▼
                                                     │          AgentCore Runtime  (Strands agent, Python)
                                                     │            ├─► Bedrock Converse: Nova 2 Lite (tool use)
                                                     │            ├─► AgentCore Browser (Playwright over CDP)
                                                     │            ├─► AgentCore Code Interpreter (shell/Python/files)
                                                     │            └─► S3 artifacts bucket ─► CloudFront (sites/*)
                                                     │ 3 Notify ──► Lambda strata-notify ──► Telegram sendMessage
                                                     └ 4 MarkDone / MarkFailed (DynamoDB)

Cross-cutting: CloudWatch (logs, dashboard, alarms) · AWS Budgets · Secrets Manager · SSM Parameter Store
               · CDK (IaC) · CodePipeline/CodeBuild (CI/CD) · per-task cost record in DynamoDB
```

**Why this shape:** the webhook Lambda returns within a second (Telegram retries slow webhooks); SQS decouples intake from work; Step Functions gives a visible, retry-safe lifecycle; the agent runs in a managed microVM session with managed browser and code tools, so there is no custom container fleet to build.

---

## 3. Fixed decisions (do not re-debate unless a gate fails)

| Topic | Decision |
|---|---|
| Region | `us-east-1` for everything |
| Model | Amazon Nova 2 Lite via inference profile ID `us.amazon.nova-2-lite-v1:0` (Converse API). Claude only if Gate G1 shows credits cover it and the one-time Anthropic form is done |
| Agent framework | Strands Agents SDK (Python) |
| Agent hosting | AgentCore Runtime (deploy with the `agentcore` starter-toolkit CLI; CodeBuild builds the image, no local Docker needed) |
| Browser | AgentCore Browser, driven by Playwright over CDP |
| Terminal/code | AgentCore Code Interpreter (default identifier `aws.codeinterpreter.v1`) |
| Language | Python 3.12 everywhere (Lambdas, agent, CDK) |
| IaC | AWS CDK in Python |
| Chat | Telegram bot, webhook mode, allow-listed chat IDs |
| Workflow | Step Functions **Standard** (Express cannot wait for task tokens, needed for stretch takeover) |
| Naming | Resource prefix `strata-` |
| Demo targets | `https://www.saucedemo.com` (S1) and `https://books.toscrape.com` (S3, S4): practice sites made for automation |
| Never | NAT Gateway, always-on EC2/Fargate, real payments, real personal accounts |

---

## 4. Facts checked (2026-12-05) and facts still to verify

**Checked against AWS documentation and announcements:**

- Nova 2 Lite is on Bedrock, supports the Converse API and tool calling; model ID `amazon.nova-2-lite-v1:0`, geo/global profiles use the `us.` / `global.` prefix; us-east-1 is supported.
- The Bedrock "Model access" page was retired: serverless models are enabled automatically on first use. Anthropic models still need a one-time use form. Nova needs nothing.
- AgentCore (Runtime, Browser, Code Interpreter) is generally available (since 2025-10-13). Runtime hosts Strands agents.
- Starter toolkit flow: `pip install bedrock-agentcore strands-agents bedrock-agentcore-starter-toolkit` → `agentcore configure -e <file.py> [--execution-role <ARN>]` → `agentcore launch` (builds with CodeBuild) → `agentcore invoke '{"prompt":"..."}'` → `agentcore destroy`. Config is saved in `.bedrock_agentcore.yaml`. Runtime containers are ARM64 (toolkit handles it).
- Agent code shape: `BedrockAgentCoreApp()` + `@app.entrypoint` + `app.run()`. Invoke from code with boto3 client `bedrock-agentcore`, `invoke_agent_runtime(agentRuntimeArn, runtimeSessionId, payload, qualifier="DEFAULT")`.
- Runtime sessions idle for 15 minutes are terminated; async tasks are supported (`add_async_task` / `complete_async_task`).
- Browser: `from bedrock_agentcore.tools.browser_client import browser_session`; `with browser_session(region) as client: ws_url, headers = client.generate_ws_headers()`; Playwright `chromium.connect_over_cdp(ws_url, headers=headers)`. Strands integration: `from strands_tools.browser import AgentCoreBrowser`. IAM actions include `bedrock-agentcore:ConnectBrowserAutomationStream` and `ConnectBrowserLiveViewStream`. Default browser session timeout is 15 minutes.
- Code Interpreter: `invoke_code_interpreter(codeInterpreterIdentifier, sessionId, name, arguments)` with tool names `executeCode`, `executeCommand`, `readFiles`, `writeFiles`, `listFiles`, `removeFiles`, `startCommandExecution`, `getTask`, `stopTask`.
- CDK: `aws_cdk.aws_bedrockagentcore` (in `aws-cdk-lib`) has a `Runtime` L2 construct and `CfnRuntime`.

**NOT verified: test early, never assume:**

| Item | Where it is tested |
|---|---|
| Your $160 credits cover Bedrock and AgentCore | Gate G1 (Billing page + next-day Cost Explorer) |
| Any account-plan restriction (e.g. a free-plan account blocking a service) | Gate G1: if an error mentions plan/subscription, check Billing docs before changing the plan |
| Unit prices (Nova 2 Lite tokens, AgentCore per-second rates) | Phase 7: copy from official pricing pages on the day; do not trust numbers from chats or blog posts |
| Concurrent-session quotas for AgentCore | Phase 9/10: check Service Quotas console first |
| Libraries inside Code Interpreter (`openpyxl`, `pandas`) and whether it has internet | Gate G2 |
| Nova 2 Lite's reliability with the Strands browser tool | Phase 5 decision gate DG-5 |
| Exact live-view URL lifetime and the takeover handoff design | Stretch phase, read the current docs then |
| Exact parameter names of `start_code_interpreter_session` / `stop_code_interpreter_session` | Gate G2, check the boto3 docs |

---

## 5. Repository layout

```
strata/
├── ROADMAP.md  AGENTS.md  PROGRESS.md  DECISIONS.md  README.md
├── infra/                    # CDK app (Python): stacks, constructs, costs.yaml
├── services/                 # Lambda code
│   ├── ingest/  starter/  run_agent/  notify/  scheduler_cmds/
│   └── common/               # telegram.py, ddb.py, config.py, logging.py
├── agent/                    # AgentCore Runtime code
│   ├── main.py  prompts.py  requirements.txt
│   └── tools/                # code_tools.py, browser_tools.py, artifacts.py, kv.py
├── scripts/                  # gate_*.py smoke tests, set_webhook.py, helpers
├── eval/                     # scenarios.yaml, run_eval.py, results/
├── tests/                    # pytest unit tests
└── docs/                     # architecture.md/png, report/, demo-script.md
```

`.gitignore` must include: `.venv/ node_modules/ cdk.out/ .env *.pem .DS_Store __pycache__/ eval/results/*.png` (keep CSVs). Decide in Phase 0 whether `.bedrock_agentcore.yaml` is committed (it contains the account ID and ARNs: keep the repo **private**).

---

## 6. Schedule (4 weeks) and effort

| Week | Phases | Approx. hours |
|---|---|---|
| 1 | 0 Workstation · 1 Feasibility gates · 2 Core chat loop | 2 + 4 + 10 |
| 2 | 3 Agent on AgentCore + code tools (S2) · 4 Step Functions workflow | 12 + 10 |
| 3 | 5 Browser tools (S1, S3) · 6 Scheduled task (S4) | 16 + 4 |
| 4 | 7 Observability + cost · 8 CI/CD · 9 Evaluation · 11 Docs/report/demo · 10 Stretch (only if time) | 6 + 8 + 6 + 8 |

Total core ≈ 76 hours ≈ 19 h/week. If he has fewer hours, apply the cut line in section 9 early rather than late.

---

## 7. Phases

Notation: **DONE WHEN** = acceptance test you must run and show. **Pitfalls** = known traps.

---

### PHASE 0: Workstation and accounts (Day 1, ~2 h)

| Step | Who | Action |
|---|---|---|
| 0.1 | YOU | Tell AG: OS, whether Python 3.12 / Node / Git / AWS CLI v2 are installed. Docker is **not** required. |
| 0.2 | AG | Check versions: `python --version` (need 3.12), `node --version` (current LTS), `git --version`, `aws --version` (must be v2). Propose install commands for anything missing (winget / brew / apt) and wait for "go". |
| 0.3 | YOU | **AWS account hygiene (console):** (a) sign in as root once, enable MFA on root; (b) IAM → Users → create `strata-dev` with `AdministratorAccess` (this is a personal course sandbox; tighten later only if time allows); (c) create an access key for CLI use. Keep the key out of chat. |
| 0.4 | YOU | In **your own terminal**: `aws configure --profile strata` (region `us-east-1`, output `json`). AG then runs `aws sts get-caller-identity --profile strata`. Always use `--profile strata` (or set `AWS_PROFILE=strata`). |
| 0.5 | AG | Create the repo skeleton (section 5), `.gitignore`, `AGENTS.md`, `PROGRESS.md`, `DECISIONS.md`, `git init`, first commit. |
| 0.6 | YOU | Create a **private** GitHub repo `strata` and push (needed for CI/CD later). AG gives the exact `git remote add` / `git push` commands. |
| 0.7 | AG | Create `.venv`; install: `boto3 bedrock-agentcore bedrock-agentcore-starter-toolkit strands-agents strands-agents-tools playwright pytest aws-cdk-lib constructs pyyaml requests`. Install CDK CLI: `npm i -g aws-cdk`. (Playwright connecting to a *remote* browser normally does not need local browser binaries; run `playwright install chromium` only if an error asks for it.) |

**DONE WHEN:** `aws sts get-caller-identity --profile strata` shows the account; `python -c "import strands, bedrock_agentcore, boto3"` works; repo is pushed.

---

### PHASE 1: Feasibility gates (Days 1 to 3, ~4 h): GO / NO-GO

Purpose: find out in 3 days whether the project is buildable. **Do not start Phase 2 until G1 to G3 have a recorded result.**

| Step | Who | Action |
|---|---|---|
| 1.1 | YOU | **G1a: credits.** Billing and Cost Management → **Credits**. Paste back: credit balance, expiry, and the **Applicable products / services** list. Is Amazon Bedrock covered? Are AgentCore, Lambda, S3, CloudFront etc. covered? |
| 1.2 | YOU | **Budgets (console):** Billing → Budgets → Create budget → Cost budget → three monthly budgets of **$10, $50, $120**, each with an email alert at 100% of actual cost. Paste back the confirmation. |
| 1.3 | AG | `scripts/gate_1_nova.py`: call Bedrock Converse with `modelId="us.amazon.nova-2-lite-v1:0"`, `temperature=0`, `maxTokens=3000`, with one sample tool (e.g. `get_time`). Assert the response contains a `toolUse` block. |
| 1.4 | YOU | **G1b: next day** check Billing → Cost Explorer (filter service = Bedrock): the gate-1 call should appear, and the credits should offset it. This can lag up to ~24 h; mark G1 *provisional* until confirmed. |
| 1.5 | AG | `scripts/gate_2_code_interpreter.py`: start a Code Interpreter session (`aws.codeinterpreter.v1`), run `executeCommand` (`echo hi && python3 --version`), `executeCode` (`import openpyxl, pandas; print("ok")`), a `writeFiles`→`readFiles` round trip, test whether `pip install` / internet works, and **always stop the session in `finally`**. Record which libraries exist and whether there is internet. |
| 1.6 | AG | `scripts/gate_3_browser.py`: `browser_session("us-east-1")` → `connect_over_cdp` → open `https://www.saucedemo.com` → log in (`standard_user` / `secret_sauce`, public demo credentials) → print the 6 inventory item names and prices → save a screenshot → close. |
| 1.7 | YOU | **Telegram bot:** in Telegram, open **@BotFather** → `/newbot` → follow prompts. Keep the token private (not in chat, not in git). |
| 1.8 | AG | Write the **Gate Report** in `DECISIONS.md`: table of G1, G2, G3 = PASS / FAIL / PROVISIONAL, with evidence and what libraries/network the sandbox has. |

**Gate outcomes:**

| Result | Action |
|---|---|
| G1 fails (credits do not cover Bedrock/AgentCore) | **STOP.** Discuss with the student: ask the teacher, use a small self-funded cap (Nova Lite is cheap), or reduce scope. Do not continue silently. |
| G1 error mentions an account plan / subscription | Show him the exact error; verify in Billing docs before changing any plan. |
| G2 fails or lacks `openpyxl` | Check pip/internet; otherwise S3 uses CSV or `xlsxwriter`/`pandas` if present. Log the choice. |
| G3 fails | Check IAM actions (`ConnectBrowserAutomationStream`, `ConnectBrowserLiveViewStream`), region, and quotas. Fallback: Playwright in a Fargate container (requires re-planning: tell the student). |

**IAM for gate scripts:** because `strata-dev` is admin, permissions should not block. The *runtime execution role* (Phase 3) is where these actions matter.

**DONE WHEN:** gate report written; G3 prints 6 items; G2 and G1 results recorded.

---

### PHASE 2: Core chat loop (Week 1, ~10 h)

Goal: message the bot from a phone and get a model reply, with duplicate-safe, allow-listed, queued intake. (The agent comes later.)

| Step | Who | Action |
|---|---|---|
| 2.1 | AG | Create `infra/` CDK app (Python). Stacks: `StrataCoreStack` (data + queues + secrets refs), `StrataApiStack` (API + Lambdas), later `StrataWorkflowStack`, `StrataObsStack`. |
| 2.2 | YOU | `cdk bootstrap aws://<ACCOUNT>/us-east-1 --profile strata` after AG shows the command and he says "go". |
| 2.3 | YOU | **Secret (console):** Secrets Manager → Store a new secret → *Other type* → keys `bot_token` (from BotFather) and `webhook_secret` (AG generates a value for him to copy: `python -c "import secrets;print(secrets.token_urlsafe(32))"`; allowed chars `A-Z a-z 0-9 _ -`). Secret name: `strata/telegram`. |
| 2.4 | AG | `StrataCoreStack`: DynamoDB (on-demand) tables: `strata-updates` (pk `update_id`, TTL 24 h), `strata-tasks` (pk `task_id`; GSI `chat_id` + `created_at`), `strata-conversations` (pk `chat_id`, sk `ts`, TTL 30 d); SQS `strata-tasks` + DLQ (`maxReceiveCount=3`); S3 artifacts bucket (block public access, encryption, lifecycle expire 7 days, `RemovalPolicy.DESTROY` + `auto_delete_objects`); SSM parameter `/strata/allowed_chat_ids`; import the secret with `Secret.from_secret_name_v2`. |
| 2.5 | AG | Lambda **`strata-ingest`** (Python 3.12, 256 MB, 10 s) behind an **HTTP API** route `POST /telegram`. Logic: (1) verify header `X-Telegram-Bot-Api-Secret-Token` equals `webhook_secret` else return 403; (2) ignore non-message updates; (3) if the chat is not allow-listed, reply with "Not authorized. Your chat id is `<id>`" and stop; (4) handle `/start`, `/help`, `/status` inline; (5) dedupe by conditional put on `update_id` (duplicate → still return 200, do nothing); (6) create task row `QUEUED`; (7) send SQS message `{task_id, chat_id, text}`; (8) send "Working on it…" via Telegram; (9) return 200 fast. Always return 200 for anything Telegram should not retry. |
| 2.6 | YOU | Send any message to the bot → it replies with his chat id → he puts the id in SSM `/strata/allowed_chat_ids` (console or CLI, AG guides). |
| 2.7 | AG | `scripts/set_webhook.py`: read the secret via boto3 and call Telegram `setWebhook` with `url=<ApiUrl>/telegram`, `secret_token`, `allowed_updates=["message"]`, `drop_pending_updates=true`; then `getWebhookInfo`. (Run only after "go".) |
| 2.8 | AG | Temporary Lambda **`worker_v0`** (SQS trigger): load the last 10 turns from `strata-conversations`, call Nova 2 Lite via Converse, store the turn, reply on Telegram (split messages over 4096 chars). This is replaced in Phase 4. |
| 2.9 | AG | Unit tests (pytest) for ingest: bad secret → 403; duplicate update → no second enqueue; unauthorized chat → rejection message; `/status` works. |

**DONE WHEN:** (a) from his phone: "hello" → reply in ≲10 s; (b) replaying the same update body with `curl` does **not** create a second reply; (c) a poison message lands in the DLQ after 3 tries (AG demonstrates once); (d) tests pass; `git tag v0-chat-loop`.

**Pitfalls:** `getWebhookInfo` showing `last_error_message` (usually wrong URL or 403 from a secret mismatch) · Lambda cold-start >1 s on first call is fine; keep imports light · Telegram message limit is 4096 characters.

---

### PHASE 3: Agent on AgentCore Runtime with code tools, Scenario S2 (Week 2, ~12 h)

| Step | Who | Action |
|---|---|---|
| 3.1 | AG | `agent/main.py`: `app = BedrockAgentCoreApp()`; `@app.entrypoint def invoke(payload, context)` reads `{prompt, task_id, history}`; builds `Agent(model=BedrockModel(model_id="us.amazon.nova-2-lite-v1:0", temperature=0, max_tokens=3000), system_prompt=..., tools=[...])`; returns `{answer, artifacts, metrics}`; ends with `app.run()`. System prompt rules: act step by step, prefer tools over guessing, stop when done, list every artifact link, if stuck twice stop and explain. |
| 3.2 | AG | `agent/tools/code_tools.py` (Strands `@tool`s): `run_shell`, `run_python`, `write_file`, `read_file`, `list_files`, all via Code Interpreter. **One session per task**, created lazily, **stopped in `finally`**. Truncate outputs to ~8,000 chars. |
| 3.3 | AG | **Step budget**: a decorator shared by all tools that counts calls (max 25) and checks a wall-clock deadline (max 8 min from start). On breach, the tool returns "LIMIT REACHED: finish now and report what you have." |
| 3.4 | AG | `agent/tools/artifacts.py`: `save_artifact(sandbox_path)` reads the file from the sandbox (`readFiles`, handle text vs blob), uploads to S3 `artifacts/{task_id}/{name}`, returns a 24 h presigned URL. `publish_site(sandbox_dir)` uploads every file to `sites/{task_id}/...` with correct Content-Types and returns `https://<cloudfront>/sites/{task_id}/index.html`. (Going through the agent runtime's role and S3 avoids depending on sandbox internet access.) |
| 3.5 | AG | CDK additions: CloudFront distribution with the artifacts bucket as origin via Origin Access Control, serving only `sites/*`; the **runtime execution role** (trust `bedrock-agentcore.amazonaws.com`: copy the exact trust policy and base permissions from the current *AgentCore Runtime permissions* doc) plus: `bedrock:InvokeModel`/`InvokeModelWithResponseStream` on the Nova 2 Lite foundation-model ARN(s) **and** the `us.` inference-profile ARN; Code Interpreter and Browser actions; S3 read/write on the bucket prefixes; DynamoDB `UpdateItem` on `strata-tasks`. Outputs: role ARN, bucket name, CloudFront domain. |
| 3.6 | BOTH | Deploy the runtime with the toolkit (after "go"): `agentcore configure -e agent/main.py --execution-role <ROLE_ARN>` → pass environment variables (`ARTIFACT_BUCKET`, `SITE_BASE_URL`, `AWS_REGION`: check the CLI docs for the right flag/config) → `agentcore launch` → `agentcore invoke '{"prompt":"Say hello and run python to print 2+2"}'`. Save the runtime ARN into SSM `/strata/agent_runtime_arn`. |
| 3.7 | AG | Lambda **`strata-run-agent`** (Python 3.12, 512 MB, **timeout 900 s**): read the ARN from SSM; `client.invoke_agent_runtime(agentRuntimeArn=..., runtimeSessionId=str(uuid.uuid4()), payload=json.dumps({...}).encode(), qualifier="DEFAULT")`; read the response (support both streamed chunks and a single body); `botocore Config(read_timeout=900, retries={"max_attempts": 1})`. Never auto-retry the agent call itself (it may repeat side effects). |
| 3.8 | AG | **Lambda packaging:** the boto3 bundled in the Lambda runtime may be too old to know `bedrock-agentcore`. Bundle a recent `boto3` in a layer or asset built with `pip install --target <dir> --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.12 boto3` (no Docker needed). |
| 3.9 | BOTH | Run **S2** end to end: prompt *"Build a one-page website for a university society called 'Cloud Club' with a title, short about text and a contact section. Publish it and give me the link."* |

**DONE WHEN:** the returned CloudFront URL opens in his phone/browser and shows the page; the Code Interpreter session is stopped afterward (AG verifies in the console or via `list`/`get` APIs); S2 is added to `eval/scenarios.yaml`.

**Pitfalls:** `AccessDenied` on Bedrock (missing inference-profile ARN in IAM, or wrong region) · model "not found" (must use the `us.` profile ID) · tool-call JSON cut off (raise `max_tokens` ≥ 3000) · sandbox lacks a library (adapt per G2).

---

### PHASE 4: Step Functions workflow (Week 2, ~10 h)

| Step | Who | Action |
|---|---|---|
| 4.1 | AG | Lambda **`strata-starter`**: SQS trigger (batch size 1, `max_concurrency` 3). Calls `StartExecution` with **execution name = `task_id`** (Standard workflows treat same name + same input as idempotent, so SQS duplicates are safe). |
| 4.2 | AG | State machine **`strata-task-workflow`** (Standard), defined in CDK: `MarkRunning` (DynamoDB UpdateItem, SDK integration) → `RunAgent` (Lambda invoke; `TimeoutSeconds` ~930; **Retry only** on Lambda service/throttling errors, `MaxAttempts` 2; **Catch** all → `MarkFailed`) → `Notify` (Lambda) → `MarkDone`. `MarkFailed` also calls `Notify` with a friendly error + task id. |
| 4.3 | AG | Lambda **`strata-notify`**: sends the answer (chunked ≤ 4096 chars) and artifact links; on failure sends a short apology + task id. Replace `worker_v0` with starter + workflow. |
| 4.4 | AG | `/status` shows the last task's state; add a per-chat **daily task cap** (DynamoDB atomic counter, default 30) and Lambda reserved concurrency (e.g. 5) as cost guards. |
| 4.5 | AG | Failure tests (each shown once, with evidence): success path; agent raises an exception → `MarkFailed` + user message; forced timeout; poison SQS message → DLQ; duplicate SQS delivery → one execution. |

**DONE WHEN:** S2 works from his phone through the full pipeline; the Step Functions console shows the execution graph; a deliberately failing task produces a clear Telegram error. `git tag v1-pipeline`.

**Pitfalls:** Express workflows are not allowed (Standard only) · set `TimeoutSeconds` on every task state · keep the Lambda timeout (900) ≥ agent wall-clock limit (8 min) + overhead.

---

### PHASE 5: Browser tools, Scenarios S1 and S3 (Week 3, ~16 h): **highest risk**

| Step | Who | Action |
|---|---|---|
| 5.1 | AG | **Plan A:** add `AgentCoreBrowser(region="us-east-1")` from `strands_tools.browser` to the agent (`tools=[browser_tool.browser, ...]`). Make sure the browser session is closed at the end of every task. |
| 5.2 | AG | Run S1 **10 times** (script it) and record success, steps, time, tokens. Success = confirmation text seen *and* correct item bought. |
| 5.3 | BOTH | **Decision gate DG-5:** if Plan A succeeds ≥ 7/10 → keep it. Otherwise → Plan B. |
| 5.4 | AG | **Plan B: custom Playwright tools** (generic, not hard-coded to the demo site): `open_url`, `page_text` (trimmed, plus a list of interactive elements with role, label and selector), `click`, `fill`, `press`, `wait_for`, `screenshot` (to S3), `extract_table`. One `browser_session` per task, closed in `finally`. Re-run the 10-run test. |
| 5.5 | AG | **S1 prompt:** *"Go to https://www.saucedemo.com, log in with standard_user / secret_sauce, find the cheapest item, add it to the cart, and check out using first name Test, last name Student, postal code 12345. Tell me the item you bought and the confirmation message."* Expected (verify at test time): cheapest item is the Sauce Labs Onesie, confirmation "Thank you for your order!". (The proposal says "laptop bag"; the practice store sells different items: tell the student to word the demo accordingly.) |
| 5.6 | AG | **S3 prompt:** *"On https://books.toscrape.com open the Travel category. Compare all books on page 1 by price and rating, build an Excel spreadsheet with a script (sorted by rating then price), and send it to me."* Use `openpyxl` if G2 found it; otherwise CSV or what G2 allows. Return a presigned S3 link. |
| 5.7 | AG | **Reliability controls:** step cap 25; wall-clock 8 min; trim page text (~6,000 chars); one retry on navigation timeout; "if stuck twice, stop and report." |
| 5.8 | AG | **Cost control:** verify no browser or interpreter session remains after each run (check the AgentCore console or list APIs); alert the student if any are found. |
| 5.9 | AG | Record the 10-run results for S1 and S3 in `eval/results/` and `DECISIONS.md`. |

**Fallback ladder if DG-5 still fails after Plan B (ask the student before choosing):**
1. Improve prompts/tool output (shorter page text, element lists) and retest.
2. Try a stronger model **only if** G1 shows credits cover it (Claude needs the one-time Anthropic form and may be billed through Marketplace: confirm first).
3. Evaluate Amazon Nova Act with AgentCore Browser (check current docs and separate pricing).
4. Reduce the browser claim to "one reliable browser scenario" and report honest numbers.
5. A deterministic Playwright script for the demo flow, **clearly disclosed** as scripted in the report.

**DONE WHEN:** S1 and S3 each have 10 recorded runs with success rate, and the decision (Plan A/B/fallback) is logged. `git tag v2-browser`.

**Pitfalls:** page text too long for the model's attention · login pages that need exact credentials · agent loops on a popup (step cap catches it) · forgetting to close sessions (cost).

---

### PHASE 6: Scheduled task, Scenario S4 (Week 3, ~4 h)

| Step | Who | Action |
|---|---|---|
| 6.1 | AG | Add Telegram commands handled by `scheduler_cmds` (called from ingest): `/schedule HH:MM <prompt>`, `/schedules`, `/unschedule <id>`. Store in DynamoDB `strata-schedules` (pk `chat_id`, sk `schedule_id`). Times are **Asia/Karachi**. |
| 6.2 | AG | `/schedule` creates an **EventBridge Scheduler** schedule (`cron` expression, `ScheduleExpressionTimezone="Asia/Karachi"`) whose target is the `strata-tasks` SQS queue with input `{chat_id, text, scheduled: true}`. Create a scheduler IAM role allowed to `sqs:SendMessage` to that queue. `/unschedule` deletes it. |
| 6.3 | AG | Small agent tool `kv_get` / `kv_set` (DynamoDB item per chat + key) so a task can remember a value between runs. |
| 6.4 | BOTH | **S4 demo prompt:** `/schedule 08:00 Open https://books.toscrape.com, find the price of "A Light in the Attic", compare with the price you stored last time (kv key light_price), store the new price, and tell me whether it changed.` For the live demo, schedule it 2 minutes ahead. |

**DONE WHEN:** a schedule created from the phone fires on time and delivers a result; `/schedules` lists it; `/unschedule` removes it.

---

### PHASE 7: Observability and cost tracking (Week 4, ~6 h)

| Step | Who | Action |
|---|---|---|
| 7.1 | AG | Per task, record in `strata-tasks`: duration, tool-call count, input/output tokens (from Strands metrics), browser seconds, interpreter seconds, status, estimated cost. Emit CloudWatch **custom metrics** (namespace `Strata`: `TaskDuration`, `TaskSuccess`, `TaskCostUSD`, `ToolCalls`) via Embedded Metric Format logs from `strata-notify`. |
| 7.2 | YOU | **Unit prices:** open the official Bedrock and AgentCore pricing pages **today** and give AG the numbers (Nova 2 Lite input/output per 1M tokens; AgentCore Browser and Code Interpreter per-second CPU/memory rates). AG stores them in `infra/costs.yaml` with a `last_checked` date. Do not use prices from this file, chats or third-party posts. |
| 7.3 | AG | `StrataObsStack`: CloudWatch dashboard (SQS depth + age, Step Functions started/succeeded/failed, Lambda errors and duration, custom metrics, estimated daily cost) and alarms (DLQ depth > 0, SFN failed > 0, Lambda errors) → SNS email to the student. |
| 7.4 | AG | `/cost` command (admin chat only): today's estimated spend from DynamoDB. Compare the estimate against Billing/Cost Explorer after 1 to 2 days and note the difference in the report. |

**DONE WHEN:** the dashboard shows live data from a real task, and one alarm is tested by forcing a failure.

---

### PHASE 8: CI/CD and IaC consolidation (Week 4, ~8 h)

| Step | Who | Action |
|---|---|---|
| 8.1 | AG | Consolidate all stacks; `cdk synth` and `cdk diff` clean; unit tests run in CI. |
| 8.2 | BOTH | **Pipeline:** CDK Pipelines (CodePipeline + CodeBuild) from the GitHub repo. **[YOU]** approves the GitHub connection (AWS CodeConnections) in the console; AG provides the click path. Stages: Source → Build/Test (`pytest`, `cdk synth`) → Deploy. Fallback if the connection is troublesome: a CodeBuild project triggered by a GitHub webhook that runs `cdk deploy`. |
| 8.3 | AG | **Agent runtime in IaC:** the documented path is the starter toolkit; AWS CDK also has `aws_cdk.aws_bedrockagentcore.Runtime` (code asset or container image). Evaluate both against current docs: (a) toolkit launched from a CodeBuild step, or (b) CDK `Runtime` with a code asset (avoids local Docker). Choose one, log it in `DECISIONS.md`. If it stays manual, **state this gap honestly in the report**. |
| 8.4 | BOTH | Demonstrate: push a trivial change → pipeline deploys → screenshot of the run. |

**DONE WHEN:** a push to `main` triggers a successful pipeline run; `cdk destroy` + `cdk deploy` rebuilds the system from scratch (do this once on a quiet day; AG confirms resources recreate and the Telegram webhook still works after re-running `set_webhook.py`).

---

### PHASE 9: Evaluation (Week 4, ~6 h)

| Step | Who | Action |
|---|---|---|
| 9.1 | AG | `eval/run_eval.py`: for each scenario in `eval/scenarios.yaml`, run **N = 10** tasks by starting executions directly, poll DynamoDB until finished, record: success (auto-check rule where possible, else a manual column the student fills), duration, tool calls, tokens, estimated cost, failure category. Output `eval/results/<date>_<scenario>.csv`. |
| 9.2 | AG | Summary table + charts (matplotlib) in `docs/`: success rate per scenario, p50/p95 duration, average cost per task, failure categories (timeout, wrong action, tool error, site change). |
| 9.3 | BOTH | Check unit prices and totals against Cost Explorer. Report the real total spent and credits remaining. |
| 9.4 | AG | **Concurrency (only if the quota check passes):** open Service Quotas for AgentCore and Lambda; if limits allow, run 5, then 10, then up to 20 simultaneous tasks (cap with `max_concurrency` raised temporarily). Record queue wait, failures, throttling, cost. If quotas are low, report that as a finding. |

**DONE WHEN:** result CSVs exist for S1 to S4 with honest success rates and a cost-per-task figure.

---

### PHASE 10: Stretch goals (only if Phases 0 to 9 are done and at least 3 working days remain)

Ask the student which to attempt, in this order of value. For each: research the **current** docs first, write a mini-plan, get "go".

| # | Stretch | Sketch |
|---|---|---|
| A | **Human takeover** | `request_human_help` tool pauses the task and keeps the browser session alive; the workflow waits using `.waitForTaskToken` (Standard only) with a timeout; a small web page (S3 + CloudFront) gets a fresh live-view URL from AgentCore Browser, lets the user take control and then resume, which calls `SendTaskSuccess`. Read the current AgentCore Browser live-view docs and AWS sample code before designing; URL lifetimes and takeover APIs must be taken from the docs, not from memory. |
| B | **Concurrency to 20** | Extension of 9.4 with a dashboard screenshot. |
| C | **Cognito multi-user** | Replace the chat-id allowlist with Cognito-backed registration via a simple web sign-in that links a Telegram chat id. |
| D | **Fargate web server** | One tool launches a tiny container (web server) on ECS Fargate and returns its address; auto-stops after a timeout. Demonstrates containers vs managed sandboxes. |

---

### PHASE 11: Documentation, report and demo (last 3 to 4 days, ~8 h)

| Step | Who | Action |
|---|---|---|
| 11.1 | AG | `README.md`: what Strata is, architecture, setup, how to run the pipeline, costs, teardown. |
| 11.2 | AG | Architecture diagram (Mermaid → export PNG, or draw.io): the diagram in section 2 as the base. Save to `docs/architecture.png`. |
| 11.3 | AG | Report skeleton in `docs/report/`: 1 Introduction · 2 Problem · 3 Architecture and design decisions (managed vs self-managed trade-offs) · 4 Implementation (per phase) · 5 Evaluation (tables, charts) · 6 Cost analysis · 7 Limitations and honest failures · 8 Lessons learned · 9 Future work. Fill what is already known; leave `TODO` markers for the student. |
| 11.4 | BOTH | **Demo script** (`docs/demo-script.md`), ≤ 5 minutes: show Telegram → S2 (site link) → S1 (shopping) → S3 (spreadsheet) → S4 (scheduled) → dashboard + Step Functions graph + cost per task. Run every scenario once the day before. Record a **backup video** in case the live demo fails. Pre-warm: send one trivial task 2 minutes before. |
| 11.5 | BOTH | **Teardown plan** (after grading): `cdk destroy`, `agentcore destroy`, delete the secret, ECR repos and log groups the toolkit created, empty S3 buckets, delete Budgets/alarms if desired; confirm in Cost Explorer that daily cost is $0 for 2 days. |

**DONE WHEN:** repo, diagram, report draft, demo script and backup video exist.

---

## 8. Troubleshooting playbook

| Symptom | Likely cause | Check / fix |
|---|---|---|
| `AccessDeniedException` calling Bedrock | IAM lacks the inference-profile ARN or the foundation-model ARN; wrong region | Allow both; confirm region `us-east-1`; use `us.amazon.nova-2-lite-v1:0` |
| "Model not found / not supported" | Using bare `amazon.nova-2-lite-v1:0` in a region that needs a profile | Use the `us.` inference profile ID |
| Tool-call JSON truncated or invalid | `maxTokens` too low | `maxTokens ≥ 3000`, `temperature` 0 |
| Telegram webhook silent | Wrong URL, secret mismatch (403), no allowlist | `getWebhookInfo` → `last_error_message`; Lambda logs |
| Telegram sends the same update repeatedly | Webhook responded slowly or non-200 | Return 200 fast; dedupe on `update_id` |
| `bedrock-agentcore` client not found in Lambda | Lambda's built-in boto3 too old | Bundle a recent boto3 (step 3.8) |
| `agentcore launch` fails | Missing CodeBuild/ECR/IAM permission, or wrong region | Read the error; use admin profile; confirm region |
| Agent never finishes | No step cap, loops on a popup | Step budget + wall-clock limit (step 3.3) |
| Lambda times out at 900 s | Task too long | Lower agent wall-clock to 8 min; shorten tasks |
| Sandbox lacks a library | Code Interpreter image limits | Check G2 result; use CSV or another available library |
| Costs rising with no tasks | Orphaned browser/interpreter sessions, standing resources | List and stop sessions; check Cost Explorer by service; `cdk destroy` if unsure |
| `cdk deploy` rollback | IAM/quotas/name collision | Read CloudFormation events; fix the one failing resource |

**Debugging protocol (when the student says `stuck`):** (1) ask which step ID and the exact error text; (2) read the relevant log group; (3) reproduce the smallest failing case; (4) one hypothesis, one change, one retest; (5) log the lesson in `DECISIONS.md`.

---

## 9. Cut line (what to drop first if time runs short)

Drop in this order, telling the student each time: (1) concurrency test beyond 5 tasks → (2) Cognito → (3) human takeover → (4) Fargate server → (5) CI/CD reduced to a simple CodeBuild deploy → (6) S4 scheduled task reduced to a fixed schedule → (7) S3 reduced to CSV output. **Never drop:** the working pipeline (Phases 2 to 4), S2, at least one browser scenario, honest evaluation, cost figures, the report.

---

## Appendix A: `AGENTS.md` (put at the repo root)

```markdown
# Strata: agent instructions
- The source of truth is ROADMAP.md. Follow section 0 (working agreement). Update PROGRESS.md after every step.
- Python 3.12, AWS CDK (Python), region us-east-1, resource prefix `strata-`, AWS profile `strata`.
- Terminal commands that create/change/delete AWS resources require explicit user approval. Never create NAT Gateways.
- Never print, request or commit secrets (bot token, access keys). Secrets live in AWS Secrets Manager.
- Verify AWS APIs/CLI flags/CDK constructs in current docs before use; log deviations in DECISIONS.md.
- Every step ends with an acceptance test and evidence. Commit after each step: `phaseN.step: message`.
- Always close/stop AgentCore Browser and Code Interpreter sessions in `finally`.
- Tests: `pytest`; infra check: `cdk synth`.
```

## Appendix B: `PROGRESS.md` and `DECISIONS.md` templates

```markdown
# PROGRESS
Current: Phase 0, step 0.1
- [ ] P0 Workstation  - [ ] P1 Gates (G1 __ G2 __ G3 __)  - [ ] P2 Chat loop  - [ ] P3 Agent+S2
- [ ] P4 Workflow  - [ ] P5 Browser (S1 __/10, S3 __/10)  - [ ] P6 S4  - [ ] P7 Observability
- [ ] P8 CI/CD  - [ ] P9 Evaluation  - [ ] P11 Docs/Demo  - [ ] P10 Stretch (A B C D)
Hours spent per phase: ...
Blockers: ...
```

```markdown
# DECISIONS
| Date | Step | Decision / deviation from ROADMAP | Reason | Evidence |
```

## Appendix C: API shapes (checked against AWS docs; re-verify before use)

```python
# Browser (AgentCore docs quickstart)
from playwright.sync_api import sync_playwright
from bedrock_agentcore.tools.browser_client import browser_session
with sync_playwright() as p:
    with browser_session("us-east-1") as client:
        ws_url, headers = client.generate_ws_headers()
        browser = p.chromium.connect_over_cdp(ws_url, headers=headers)
        page = browser.contexts[0].pages[0]
        page.goto("https://www.saucedemo.com")
```

```python
# Code Interpreter (boto3 reference; confirm start/stop parameter names in the docs)
import boto3
dp = boto3.client("bedrock-agentcore", region_name="us-east-1")
CI = "aws.codeinterpreter.v1"
# start_code_interpreter_session(...) -> sessionId   (check params)
r = dp.invoke_code_interpreter(codeInterpreterIdentifier=CI, sessionId=sid,
        name="executeCommand", arguments={"command": "ls -l"})
for event in r["stream"]:
    out = event.get("result", {}).get("structuredContent", {}).get("stdout")
# stop_code_interpreter_session(...) in finally
```

```python
# Runtime entrypoint (starter toolkit docs)
from bedrock_agentcore import BedrockAgentCoreApp
from strands import Agent
from strands.models import BedrockModel
app = BedrockAgentCoreApp()
agent = Agent(model=BedrockModel(model_id="us.amazon.nova-2-lite-v1:0", temperature=0, max_tokens=3000))
@app.entrypoint
def invoke(payload, context):
    return {"answer": str(agent(payload.get("prompt", "")))}
if __name__ == "__main__":
    app.run()

# Invoke from Lambda
client = boto3.client("bedrock-agentcore", region_name="us-east-1")
resp = client.invoke_agent_runtime(agentRuntimeArn=ARN, runtimeSessionId=str(uuid.uuid4()),
        payload=json.dumps({"prompt": "..."}).encode(), qualifier="DEFAULT")
```

## Appendix D: Source pages to consult (check for newer versions)

- AgentCore: Runtime get-started (starter toolkit), Runtime long-running/async, Browser + Playwright quickstart, Code Interpreter API reference examples, AgentCore FAQs. (docs.aws.amazon.com/bedrock-agentcore)
- Bedrock: Nova 2 Lite model card, "Simplified model access" announcement, Amazon Nova 2 migration guide.
- CDK: `aws-cdk-lib.aws_bedrockagentcore` construct library.
- Antigravity: Agent Settings (terminal command auto-execution), Rules/Workflows/Skills docs.
- Telegram Bot API: `setWebhook` (secret_token), `getWebhookInfo`, message length limits.

*End of roadmap.*
