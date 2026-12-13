# Strata Live Demo Script (<= 5 Minutes)

## Pre-Demo Checklist (T - 5 Minutes)
1. Confirm `0` lingering ECS tasks:
   ```powershell
   aws ecs list-tasks --cluster strata-cluster --desired-status RUNNING --profile strata --region us-west-2
   ```
2. Confirm Telegram webhook is healthy:
   ```powershell
   .venv\Scripts\python.exe scripts/set_webhook.py
   ```
3. Pre-warm once (`T - 2 min`) by sending `/status` to `@Strataabot` on Telegram so Lambda containers are warm.
4. Keep two browser tabs open:
   - AWS Step Functions Console (`strata-task-workflow` in `us-west-2`)
   - CloudWatch Dashboard (`strata-dashboard` in `us-west-2`)
5. Have backup recording ready in case of campus Wi-Fi issues.

---

## 5-Minute Walkthrough

### 0:00 – 0:45 | Architecture & Zero-Idle Cloud Design
- Show `docs/architecture.md` diagram.
- Highlight: 5 CDK stacks in `us-west-2`, **0 NAT Gateways**, **0 always-on servers**, ephemeral ECS Fargate (`ecs:runTask.sync`) spun up per task and destroyed on exit, Telegram webhook -> SQS -> Step Functions Standard -> Fargate (Strands + Playwright + `openpyxl`) -> S3 private artifacts + HTTPS `/sites/{proxy+}` -> DynamoDB + CloudWatch EMF.

### 0:45 – 2:00 | Live Demo 1 — Scenario S2 (Autonomous Web App Build & HTTPS Publish)
- On phone, send to `@Strataabot`:
  > Build a clean static website for NUTECH Cloud Club with a hero section, 3 feature cards, and a dark modern theme, then publish it and send me the live URL.
- Show `"Working on it..."` immediate webhook ack (`< 1 s`).
- Switch to Step Functions Console: show `MarkRunning -> RunAgent (EcsRunTask) -> NotifySuccess -> MarkDone` executing live.
- Tap the returned `https://.../sites/<task_id>/index.html` link in Telegram and display the live HTTPS site.

### 2:00 – 3:15 | Live Demo 2 — Scenario S1 (Autonomous Browser Shopping) or S3 (Excel Report)
- Send S1 prompt to `@Strataabot`:
  > Go to https://www.saucedemo.com, log in with standard_user / secret_sauce, find the cheapest item, add it to the cart, and check out using first name Test, last name Student, postal code 12345. Tell me the item you bought and the confirmation message.
- Show the reply naming **Sauce Labs Onesie** and `"Thank you for your order!"` (plus the S3 presigned screenshot if requested).
- *(Optional backup)* Show a generated S3 presigned `.xlsx` file from S3 (`books.toscrape.com` Travel category sorted by rating then price).

### 3:15 – 4:15 | Live Demo 3 — Scenario S4 (Scheduled Task + Persistent KV Memory) & Observability
- Send `/schedule <HH:MM two mins ahead> Open https://books.toscrape.com, find the price of "A Light in the Attic", compare with kv key light_price, save the new price, and tell me if it changed.`
- Send `/schedules` to show the EventBridge Scheduler entry (`Asia/Karachi`), and `/cost` to show today's estimated spend from DynamoDB.
- Switch to CloudWatch `strata-dashboard`: show live `TaskDuration`, `TaskSuccess`, `ToolCalls`, `TaskCostUSD`, SQS depth, and Step Functions metrics.

### 4:15 – 5:00 | Evaluation Results, Trade-offs & Q&A
- Show `docs/report/eval_charts.png` and `docs/report/eval_summary.md` (measured success rates, p50/p95 latency, cost per task).
- Summarize the real cloud engineering trade-off: handling AWS account quota limits (AgentCore/Bedrock/CloudFront/CodeBuild) via ephemeral Fargate, Secrets-backed Gemini Flash-Lite, API Gateway S3 proxy, and GitHub Actions CI/CD.

---

## Post-Grading Teardown Plan (To Guarantee `$0` Ongoing Cost)
1. Unschedule any active Telegram schedules (`/schedules` -> `/unschedule <id>`).
2. Destroy all 5 CDK stacks:
   ```powershell
   cd D:\[Project]\Strata\infra
   cdk destroy --all --force --profile strata
   ```
3. Verify and clean up retained resources if any remain:
   - Delete ECR repository `strata-agent` (`aws ecr delete-repository --repository-name strata-agent --force --profile strata --region us-west-2`).
   - Empty & delete S3 artifacts bucket if retained.
   - Delete Secrets Manager secrets (`strata/telegram`, `strata/llm`) with `--force-delete-without-recovery` to stop the `$0.40/secret/month` charge.
   - Delete CloudWatch log groups (`/ecs/strata-agent`, `/aws/lambda/strata-*`).
4. Check AWS Cost Explorer after 48 hours to confirm `$0.00/day`.
