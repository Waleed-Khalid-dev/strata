# Strata: An Autonomous Ephemeral Cloud AI Agent Platform on AWS

**Course:** CS471 — Cloud Computing  
**Institution:** National University of Technology (NUTECH), Islamabad  
**Student:** Waleed Khalid (`[TODO: Roll Number]`)  
**Instructor:** Sir Moiz  
**Repository:** https://github.com/Waleed-Khalid-dev/strata  
**Date:** December 2026

---

## 1. Executive Summary

**Strata** is a serverless-orchestrated, zero-idle autonomous AI agent platform deployed in AWS (`us-west-2`). Users send plain-language tasks through Telegram (`@Strataabot`), and Strata orchestrates isolated, ephemeral **AWS ECS Fargate** execution sandboxes equipped with Python 3.12, Strands Agents SDK, headless **Playwright Chromium**, `openpyxl`, and scoped `/tmp` workspace tools. Each container spins up on demand, completes multi-step web browsing, code generation, or spreadsheet synthesis, publishes outputs to a private S3 bucket (exposed over HTTPS via API Gateway or presigned URLs), logs structured metrics to DynamoDB and CloudWatch, and terminates immediately — yielding **`$0.00/hr` idle compute cost** and **0 NAT Gateways**.

Across live end-to-end Step Functions evaluation of all four core scenarios (S1–S4), Strata achieved a **100% pass rate (12/12 runs: S1 5/5, S2 1/1, S3 5/5, S4 1/1)** plus a live scheduled EventBridge execution (`Asia/Karachi`), at an average Fargate compute cost of **`$0.00023–$0.00060` per task** and `0` leaked/orphaned containers.

---

## 2. Problem Statement & Objectives

Modern LLM chat interfaces can generate text and code snippets, but they cannot autonomously execute code, operate a real web browser across multi-page workflows, publish live web artifacts, or run recurring cloud monitors without leaving expensive virtual machines running 24/7. Strata solves this by combining:

1. **Asynchronous Serverless Ingress:** Sub-second Telegram webhook acknowledgment with HMAC-style secret validation, chat allowlisting, atomic deduplication, and daily rate limits.
2. **Durable Cloud Orchestration:** Standard AWS Step Functions coordinating task state transitions, native synchronous Fargate execution (`ecs:runTask.sync`), retry/catch failure handling, and chunked Telegram notifications.
3. **Ephemeral Sandboxed Execution:** Per-task Fargate containers (`1 vCPU / 2 GB`) with strict tool-call (`25`) and wall-clock (`480 s`) budgets that guarantee clean exit.
4. **Full Infrastructure-as-Code & Observability:** Five AWS CDK (Python) stacks, GitHub Actions CI/CD (`pytest`, `cdk synth`, ECR Docker builds), CloudWatch EMF custom metrics, dashboard, and operational alarms.

---

## 3. System Architecture

Strata is deployed across **5 modular AWS CDK stacks** in `us-west-2` (see [docs/architecture.md](../architecture.md) for the full Mermaid diagram):

| Stack | AWS Services | Responsibility |
|---|---|---|
| `StrataCoreStack` | DynamoDB (5 tables), SQS (+ DLQ), S3 (`BLOCK_ALL`), Secrets Manager, SSM Parameter Store, IAM | Persistent state (`strata-updates`, `strata-tasks`, `strata-conversations`, `strata-schedules`, `strata-kv`), durable task queue, private 7-day artifact storage, allowlist, scheduler IAM role |
| `StrataApiStack` | API Gateway HTTP API, Lambda (`strata-ingest`, `strata-sites`) | Telegram webhook ingress, slash commands (`/status`, `/schedule`, `/schedules`, `/unschedule`, `/cost`), atomic 30/day cap, HTTPS private S3 site proxy (`GET /sites/{proxy+}`) |
| `StrataComputeStack` | VPC (public-only, 0 NAT Gateways), Security Group (outbound-only), ECS Cluster, ECR, Fargate TaskDefinition | Isolated ephemeral agent runtime (`1 vCPU / 2 GB`, `assignPublicIp=ENABLED`, `strata-agent:latest`) |
| `StrataWorkflowStack` | Step Functions (Standard), Lambda (`strata-starter`, `strata-notify`) | Idempotent SQS-to-SFN trigger (`batch_size=1`, `max_concurrency=3`), `MarkRunning -> RunAgent -> NotifySuccess -> MarkDone` (`Catch -> MarkFailed -> NotifyFailed`), CloudWatch EMF metrics |
| `StrataObsStack` | CloudWatch Dashboard, CloudWatch Alarms, SNS Topic | Real-time telemetry (`strata-dashboard`), `Strata/*` custom metrics (`TaskDuration`, `TaskSuccess`, `ToolCalls`, `TaskCostUSD`), alerting (`strata-dlq-not-empty`, `strata-workflow-failed`, `strata-ingest-errors`) |

---

## 4. Real-World Cloud Engineering Trade-offs & Pivots

Building on a real student AWS account exposed four concrete cloud quota and entitlement constraints. Every pivot was documented with empirical evidence in [docs/DECISIONS.md](../DECISIONS.md):

1. **Amazon Bedrock AgentCore (`0.0` quota) -> Ephemeral AWS ECS Fargate (`ecs:runTask.sync`):**
   AWS Support formally denied quota restoration for Bedrock AgentCore on December 9, 2026. Pivoting to `us-west-2` ephemeral Fargate (`8.0` On-Demand vCPUs active) preserved full container isolation, Playwright Chromium execution, and `$0` idle cost while adding full control over the container image (`agent/Dockerfile`).
2. **Amazon Bedrock Nova (`0.0` quota) -> Google Gemini 3.5 Flash-Lite (`strata/llm`):**
   When Bedrock inference quotas remained `0.0`, Strata switched its Strands model adapter to `gemini-3.5-flash-lite` via AWS Secrets Manager (`strata/llm`), keeping 95% of the platform on native AWS infrastructure while enabling fast tool calling within free-tier quotas.
3. **Amazon CloudFront (unverified-account block) -> API Gateway `GET /sites/{proxy+}` (`strata-sites` Lambda):**
   CloudFront distribution creation failed with `AccessDenied: Your account must be verified`. Routing `GET /sites/{proxy+}` through the existing HTTPS HTTP API to a read-only S3 proxy Lambda preserved HTTPS delivery, kept the S3 bucket completely private (`BLOCK_ALL`), and cost `$0` at idle.
4. **AWS CodeBuild (`0.0` concurrent builds) -> GitHub Actions CI/CD:**
   Moving `pytest`, `cdk synth`, and Docker builds to GitHub Actions (`.github/workflows/ci-cd.yml` and `.github/workflows/build-agent.yml`) unblocked automated ECR pushes (`~686 MB` image in ~2 minutes) at `$0` CI cost.

---

## 5. Implementation Highlights & Hardening

- **Idempotency at Two Layers:** Telegram webhook retries are deduplicated in `strata-updates` (`attribute_not_exists(update_id)`), and SQS redeliveries are deduplicated in `strata-starter` by naming the Standard Step Functions execution `task_id` (`ExecutionAlreadyExists` returns `{started: 0, duplicates: 1}`).
- **Playwright Thread-Affinity Fix:** Strands invokes `@tool` functions on worker threads, which caused `sync_playwright().stop()` in `main.py`'s main-thread `finally` block to raise `greenlet.error: cannot switch to a different thread`. Refactoring `BrowserSession` to pin initialization, all 8 browser tools, and teardown onto a single dedicated `ThreadPoolExecutor(max_workers=1)` eliminated exit-code-1 shutdown crashes and raised S1/S3 Step Functions pass rates to 100%.
- **Strict Security Hygiene:** Public repository contains zero secrets, zero AWS Account IDs, and zero runtime ARNs. Secrets live exclusively in AWS Secrets Manager; S3 enforces `BLOCK_ALL`; path-traversal checks protect both agent file tools and `strata-sites`.

---

## 6. Evaluation Methodology & Measured Results

All four core scenarios were executed end-to-end through AWS Step Functions (`eval/run_eval.py`) against live targets and verified automatically against deterministic assertions (order confirmation text, HTTP 200 HTML content check, HTTP 200 `.xlsx` download check, and DynamoDB KV state):

| Scenario | Description | Runs | Pass Rate | p50 E2E (s) | p95 E2E (s) | Avg Agent (s) | Avg Tool Calls | Avg Fargate Cost (USD) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **S1** | Autonomous shopping on `saucedemo.com` (cheapest item: Sauce Labs Onesie) | 5/5 | 100.0% | 91.81 | 97.38 | 20.94 | 14.0 | $0.000287 |
| **S2** | Build & publish static "Cloud Club" web app via HTTPS `/sites/` | 1/1 | 100.0% | 85.64 | 85.64 | 19.32 | 3.0 | $0.000265 |
| **S3** | Scrape `books.toscrape.com` Travel, sort, build `.xlsx` via `openpyxl`, upload S3 | 5/5 | 100.0% | 117.66 | 128.18 | 43.45 | 13.6 | $0.000595 |
| **S4** | Scheduled price check (`books.toscrape.com`) + `strata-kv` memory | 1/1 (+1 live cron) | 100.0% | 85.62 | 85.62 | 16.59 | 4.0 | $0.000227 |

![Strata Evaluation Charts](eval_charts.png)

### Key Observations
- **Cold-Start Breakdown:** End-to-end latency (`85–129 s`) consists of ~`65–74 s` of ECS Fargate provisioning + ECR image pull (`686 MB` Chromium image) plus `16–54 s` of actual LLM + browser execution. This is the core trade-off of `$0/hr` ephemeral containers vs always-on compute.
- **Decision Gate DG-5 (Browser Reliability):** Custom Playwright tools inside ephemeral Fargate + `gemini-3.5-flash-lite` achieved **5/5 (100%) on S1** and **5/5 (100%) on S3**, decisively exceeding the 70% reliability threshold without requiring any scripted fallback.
- **Scheduled Execution (Phase 6):** Creating `/schedule 14:47 ...` (`Asia/Karachi`) registered `strata-sched-7433bc22` in EventBridge Scheduler, fired automatically at `14:47:17 PKT` (`sched-6f712f549e55`), saved `light_price = £51.77` to `strata-kv`, delivered the Telegram reply, and deleted cleanly via `/unschedule 7433bc22`.
- **Pipeline Resilience & Observability (Phases 4 & 7):** Verified `22/22` unit tests (`pytest`), `cdk synth` across all 5 stacks, duplicate `StartExecution` idempotency (`duplicates: 1`), `0` lingering ECS tasks after all runs, live CloudWatch EMF custom metrics (`TaskDuration`, `TaskSuccess`, `ToolCalls`, `TaskCostUSD`), and live `ALARM` transitions on `strata-dlq-not-empty` and `strata-workflow-failed` delivered via SNS email (`strata-alerts`).
- **Stretch Goal A — Muse-Style Live Browser Viewing & Interactive Takeover (Phase 10):** Implemented real-time JPEG frame streaming (`s3://.../live/{task_id}/frame.jpg`) paired with a serverless dark-mode Live Browser Console (`GET /live/{task_id}`) supporting direct `(x,y)` clicks, typing, scrolling, URL navigation, **Take Over Browser**, **Hand Back to Agent**, **Drop Task** (`/stop`), and proactive auto-screenshot human decisions (`request_human_help`), plus a live Control Plane Dashboard (`GET /dashboard`) — all at `$0.00/hr` idle compute.

---

## 7. Cost Analysis & Reconciliation

Unit prices are tracked in [infra/costs.yaml](../../infra/costs.yaml) (`last_checked: 2026-12-13`):
- **Fargate (`us-west-2`, 1 vCPU / 2 GB):** `$0.0000137138 / second` (`~$0.04937 / hour`), billed only while a task runs.
- **Per-Task Cost:** `$0.00023–$0.00060` in Fargate compute (`$0.00` LLM cost within Gemini free tier; `~$0.004–$0.015` if billed at Gemini paid-tier rates of `$0.10/1M` input, `$0.40/1M` output).
- **Fixed Monthly Overhead:** `$0.80/month` (2 Secrets Manager secrets) + `~$0.07/month` (ECR image storage). **NAT Gateways: `$0.00/month`**.
- **AWS Cost Explorer Reconciliation:** Net billed spend across December 1–13, 2026 is **`$0.00`** (100% covered by AWS Free Tier and `$120.00` active AWS promotional credits; Cost Explorer trails real-time Fargate usage by ~24 hours).

---

## 8. Limitations & Future Work

1. **Fargate Cold-Start Latency (~70 s):** Pulling the `686 MB` Playwright Chromium image adds ~1 minute per task. Future work could use Fargate Seekable OCI (SOCI) lazy image loading to cut startup by ~50%.
2. **Gemini Free-Tier Rate Limits (15 RPM / 500 RPD):** Heavy concurrent bursts (>3–5 parallel tasks) would require a paid API tier or restored Bedrock quotas.
3. **Human Takeover & Multi-User Auth (Stretch Goals):** Step Functions `.waitForTaskToken` human-in-the-loop pause/resume and Amazon Cognito user mapping are straightforward extensions on the existing Standard workflow.

---

## 9. Appendices & Evidence Checklist

- `[TODO: student]` Attach screenshots of:
  1. Telegram phone conversation showing S1, S2 (with live HTTPS site), S3 (`.xlsx`), S4 (`/schedule`, `/schedules`, `/cost`).
  2. AWS Step Functions execution graph (`strata-task-workflow`).
  3. CloudWatch Dashboard (`strata-dashboard`) and Alarms.
  4. GitHub Actions green CI/CD runs (`Strata CI/CD` and `Build Strata Agent Image`).
- Raw evaluation CSVs: [`eval/results/2026-12-13_S1.csv`](../../eval/results/2026-12-13_S1.csv), [`S2`](../../eval/results/2026-12-13_S2.csv), [`S3`](../../eval/results/2026-12-13_S3.csv), [`S4`](../../eval/results/2026-12-13_S4.csv).
- Teardown instructions: [docs/demo-script.md](../demo-script.md).
