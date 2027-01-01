# Strata — Redeploy & Relaunch Runbook (From `$0` Clean State)

> **Purpose:** Strata was cleanly decommissioned on `2027-01-01` (`$0.00` AWS footprint). Use this file whenever you (or any AI coding agent) want to redeploy the entire platform from scratch in **~10 minutes** with zero guesswork.

---

## 1. Copy-Paste Prompt for Any AI Agent (One-Shot Relaunch)

Paste this exact message to Antigravity (or any coding agent) inside the `Strata` repository folder:

> Read `docs/REDEPLOY.md` and `AGENTS.md` carefully. I want to redeploy **Strata** from scratch into AWS `us-west-2` using my AWS CLI profile `strata`. Walk me through the prerequisites (re-creating Secrets Manager `strata/telegram` and `strata/llm`, plus checking GitHub Actions AWS secrets), then execute the full rebuild step-by-step: verify `.venv` + `pytest`, run `cdk bootstrap` and `cdk deploy --all`, trigger the GitHub Actions `Build Strata Agent Image` workflow to push `strata-agent:latest` to ECR, register the Telegram webhook (`scripts/set_webhook.py`), set `/strata/allowed_chat_ids` in SSM, and verify `/dashboard`, `/live/{task_id}`, and a live Telegram test. Keep idle cost at `$0.00/hr` (0 NAT Gateways, 0 always-on Fargate tasks).

---

## 2. What You Need Before Starting (3 Items)

Everything free (`strata-dev` IAM user, AWS CLI profile `strata`, AWS Budgets alerts, GitHub repo, and local `.venv`) was kept intact. You only need:

1. **AWS CLI Profile `strata`** configured for `us-west-2` (verify with `aws sts get-caller-identity --profile strata`).
2. **Telegram Bot Token** (from `@BotFather` for `@Strataabot`, or create a fresh bot) + a random webhook secret string (generate via `python -c "import secrets; print(secrets.token_urlsafe(24))"`).
3. **Google Gemini API Key** (free tier from Google AI Studio for `gemini-3.5-flash-lite`).

---

## 3. Exact Step-by-Step Redeploy Commands (Windows PowerShell)

### Step 1 — Verify Local Environment & Unit Tests
```powershell
Set-Location -LiteralPath 'D:\[Project]\Strata'
.venv\Scripts\python.exe -m pytest -v
aws sts get-caller-identity --profile strata --region us-west-2
```
*(Expected: `24 passed` and your `strata-dev` IAM identity.)*

### Step 2 — Recreate the Two Secrets in AWS Secrets Manager (`us-west-2`)
Create these two JSON secrets in the AWS Console (**Secrets Manager -> us-west-2 Oregon -> Store a new secret -> Other type of secret -> Plaintext**) — never commit them to git:

1. Secret name: **`strata/telegram`**
   ```json
   {"bot_token": "<YOUR_BOTFATHER_TOKEN>", "webhook_secret": "<YOUR_RANDOM_WEBHOOK_SECRET>"}
   ```
2. Secret name: **`strata/llm`**
   ```json
   {"api_key": "<YOUR_GEMINI_API_KEY>", "model_id": "gemini-3.5-flash-lite"}
   ```

*(Optional CLI alternative if you prefer not using the Console — never paste real secrets into chat or git.)*

### Step 3 — Bootstrap AWS CDK & Deploy All 5 Stacks (`us-west-2`)
```powershell
Set-Location -LiteralPath 'D:\[Project]\Strata\infra'
$env:Path = 'D:\[Project]\Strata\.venv\Scripts;' + [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")

cdk bootstrap --profile strata
cdk synth --profile strata
cdk deploy --all --require-approval never --profile strata
```
This deploys in dependency order (~5–7 minutes):
1. `StrataCoreStack` (5 DynamoDB tables, SQS + DLQ, private S3 bucket, SSM `/strata/allowed_chat_ids`, Scheduler role, Secrets refs)
2. `StrataApiStack` (HTTP API Gateway, `strata-ingest`, `strata-sites`, `strata-dashboard`)
3. `StrataComputeStack` (Public-only VPC with **0 NAT Gateways**, ECS Cluster `strata-cluster`, ECR `strata-agent`, Fargate TaskDef)
4. `StrataWorkflowStack` (Standard Step Functions `strata-task-workflow`, `strata-starter`, `strata-notify`)
5. `StrataObsStack` (CloudWatch Dashboard `strata-dashboard`, 3 Alarms, SNS `strata-alerts`)

> **Note on Outputs:** Copy the new `StrataApiStack.ApiUrl` and `StrataApiStack.DashboardUrl` printed at the end (API Gateway generates a fresh random subdomain on each brand-new deploy).

### Step 4 — Build & Push the Agent Docker Image to ECR (`strata-agent:latest`)
Because AWS CodeBuild has `0` concurrent builds on this account, GitHub Actions builds and pushes the `~686 MB` Playwright Chromium image to ECR for free:
1. Ensure GitHub Repository Secrets (`Settings -> Secrets and variables -> Actions`) have valid `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` for `strata-dev`.
2. Open GitHub -> **Actions** -> **Build Strata Agent Image** -> click **Run workflow** (`main`).
3. Wait ~2 minutes until the job turns green, then verify the image exists in ECR:
   ```powershell
   aws ecr describe-images --repository-name strata-agent --profile strata --region us-west-2
   ```

### Step 5 — Allowlist Your Telegram Chat ID & Register Webhook
1. Put your Telegram chat ID (`9048601428`, or send `/start` after step 2 to see your chat ID) into SSM Parameter Store:
   ```powershell
   aws ssm put-parameter --name "/strata/allowed_chat_ids" --value "9048601428" --type String --overwrite --profile strata --region us-west-2
   ```
2. Register the new API Gateway URL + webhook secret with Telegram:
   ```powershell
   Set-Location -LiteralPath 'D:\[Project]\Strata'
   .venv\Scripts\python.exe scripts/set_webhook.py
   ```
   *(If `api.telegram.org` is blocked on your local ISP, enable a VPN/proxy briefly or call Telegram's `setWebhook` URL from your phone browser.)*

### Step 6 — Optional: Re-subscribe SNS Alert Email
- AWS Console (`us-west-2`) -> **SNS** -> **Topics** -> `strata-alerts` -> **Create subscription** -> Protocol: **Email** -> confirm the link in your inbox.

### Step 7 — Smoke Test Everything Live
1. Open the new `DashboardUrl` (`/dashboard`) — confirms HTTP `200`.
2. Send `/status` and `/dashboard` to `@Strataabot` on Telegram.
3. Run a quick live browser test:
   > `Go to https://www.saucedemo.com, log in with standard_user / secret_sauce, find the cheapest item, add it to the cart, and check out using first name Waleed, last name Khalid, postal code 12345.`
4. Verify zero lingering ECS containers:
   ```powershell
   aws ecs list-tasks --cluster strata-cluster --desired-status RUNNING --profile strata --region us-west-2
   ```

---

## 4. Decommissioning Back to `$0.00` Again

Whenever you are done using Strata again, tell any agent:
> *"Follow Section 4 of `docs/REDEPLOY.md` to tear down all billable AWS resources back to `$0.00` while keeping free items (IAM user, AWS Budgets, GitHub repo)."*

Exact commands:
```powershell
# 1. Destroy all 5 Strata stacks
Set-Location -LiteralPath 'D:\[Project]\Strata\infra'
$env:Path = 'D:\[Project]\Strata\.venv\Scripts;' + [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
cdk destroy --all --force --profile strata

# 2. Force-delete Secrets Manager secrets ($0.40/secret/mo -> $0)
aws secretsmanager delete-secret --secret-id strata/telegram --force-delete-without-recovery --profile strata --region us-west-2
aws secretsmanager delete-secret --secret-id strata/llm --force-delete-without-recovery --profile strata --region us-west-2

# 3. Delete any retained ECR repos, S3 buckets, CloudWatch log groups, and CDKToolkit
#    (then audit all services = 0 in us-west-2 and us-east-1)
```
