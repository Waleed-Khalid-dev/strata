# Strata

Autonomous AI Agent Platform on AWS (`us-west-2`, CS471 Cloud Computing Project, NUTECH Islamabad).

Strata accepts plain-language tasks from Telegram (`@Strataabot`), queues and orchestrates them through **AWS Step Functions (Standard)**, and executes each task inside an isolated, ephemeral **AWS ECS Fargate** container (Python 3.12, Strands Agents SDK, headless Playwright Chromium, `openpyxl`, and sandboxed `/tmp` execution) that terminates immediately upon completion (`$0.00/hr` idle compute). LLM inference uses **Google Gemini 3.5 Flash-Lite** (`gemini-3.5-flash-lite`) with credentials stored in AWS Secrets Manager.

## Core Capabilities (Scenarios S1–S4)

| Scenario | Capability | Target / Output |
|---|---|---|
| **S1** | Autonomous web shopping | Logs into `saucedemo.com`, finds the cheapest item (**Sauce Labs Onesie**), completes checkout, and reports order confirmation |
| **S2** | Build & publish web app | Generates a static HTML/CSS website, uploads to private S3, and returns a live HTTPS URL via `GET /sites/{task_id}/index.html` |
| **S3** | Web scraping & Excel synthesis | Scrapes `books.toscrape.com` (Travel), sorts by rating then price, builds an `.xlsx` spreadsheet with `openpyxl`, and returns a presigned S3 link |
| **S4** | Scheduled monitoring + KV memory | `/schedule HH:MM <prompt>` creates an EventBridge Scheduler (`Asia/Karachi`) cron rule backed by `strata-kv` DynamoDB state |

## AWS Architecture (5 CDK Stacks, `us-west-2`)

- **`StrataCoreStack`**: DynamoDB (`strata-updates`, `strata-tasks`, `strata-conversations`, `strata-schedules`, `strata-kv`), SQS (`strata-tasks` + `strata-tasks-dlq`), private S3 artifacts bucket (`BLOCK_ALL`, 7-day expiry), SSM `/strata/allowed_chat_ids`, EventBridge Scheduler IAM role, Secrets Manager references (`strata/telegram`, `strata/llm`).
- **`StrataApiStack`**: API Gateway HTTP API (`strata-http-api`), `POST /telegram` -> `strata-ingest` Lambda (webhook secret validation, allowlist, idempotent deduplication, 30/day cap, `/status`, `/schedule`, `/schedules`, `/unschedule`, `/cost`), `GET /sites/{proxy+}` -> `strata-sites` Lambda (private S3 HTTPS proxy).
- **`StrataComputeStack`**: Public-only VPC (**0 NAT Gateways**), outbound-only security group, ECS Cluster `strata-cluster`, ECR `strata-agent`, ephemeral Fargate task definition (`1 vCPU / 2 GB`).
- **`StrataWorkflowStack`**: Standard Step Functions `strata-task-workflow` (`MarkRunning -> RunAgent (ecs:runTask.sync) -> NotifySuccess -> MarkDone`, `Catch -> MarkFailed -> NotifyFailed`), `strata-starter` Lambda (`batch_size=1`, `max_concurrency=3`, idempotent `StartExecution`), `strata-notify` Lambda (chunked Telegram replies + CloudWatch EMF metrics).
- **`StrataObsStack`**: CloudWatch Dashboard `strata-dashboard`, SNS `strata-alerts`, alarms for DLQ depth, Step Functions failures, and ingest Lambda errors.

See [docs/architecture.md](docs/architecture.md) for the full Mermaid diagram and architectural trade-offs.

## Setup & Deployment

```powershell
# 1. Local Python 3.12 virtualenv & unit tests
python -m venv .venv
.venv\Scripts\pip install -r agent/requirements.txt pytest aws-cdk-lib constructs pyyaml requests
.venv\Scripts\python.exe -m pytest -v

# 2. Populate secrets in AWS Secrets Manager (us-west-2)
#    strata/telegram: {"bot_token": "...", "webhook_secret": "..."}
#    strata/llm:      {"api_key": "...", "model_id": "gemini-3.5-flash-lite"}

# 3. Synthesize & deploy all 5 CDK stacks
cd infra
cdk synth --profile strata
cdk deploy --all --require-approval never --profile strata

# 4. Register Telegram webhook
cd ..
.venv\Scripts\python.exe scripts/set_webhook.py
```

## CI/CD

- [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml): Runs `pytest -v` and `cdk synth` on every push/PR to `main`, with optional manual `cdk deploy --all`.
- [`.github/workflows/build-agent.yml`](.github/workflows/build-agent.yml): Runs agent unit tests, builds `agent/Dockerfile` (`Python 3.12 + Playwright Chromium + openpyxl`), and pushes `:latest` and `:<short-sha>` to Amazon ECR in `us-west-2`.

## Cost Guardrails & Teardown

- **Idle cost:** `$0.00/hr` compute (0 NAT Gateways, 0 always-on EC2/Fargate services). Only fixed monthly cost is Secrets Manager (`$0.80/month` for 2 secrets) + ECR storage (`~$0.07/month`).
- **Per-task cost:** `~$0.0002–$0.0015` (see [infra/costs.yaml](infra/costs.yaml) and [docs/report/eval_summary.md](docs/report/eval_summary.md)).
- **Teardown after grading:** See [docs/demo-script.md](docs/demo-script.md) (`cdk destroy --all --force`, delete ECR repo, S3 bucket, secrets, and log groups).

## Documentation

All project plans, logs, decisions, evaluation artifacts, and report drafts live inside [`docs/`](docs/INDEX.md):
- [docs/INDEX.md](docs/INDEX.md) — Guide to every document in the repo
- [docs/architecture.md](docs/architecture.md) — System architecture diagram & design trade-offs
- [docs/ROADMAP.md](docs/ROADMAP.md) — Phase-by-phase build roadmap
- [docs/PROGRESS.md](docs/PROGRESS.md) — Live phase & step progress tracker
- [docs/DECISIONS.md](docs/DECISIONS.md) — Architectural decisions, pivots, and supporting evidence
- [docs/timeline.md](docs/timeline.md) — Chronological engineering & troubleshooting diary
- [docs/demo-script.md](docs/demo-script.md) — 5-minute live demo script & teardown plan
- [docs/report/report_draft.md](docs/report/report_draft.md) — Full CS471 project report draft
