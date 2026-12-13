# Strata — 5-Minute "Jaw-Drop" Live Presentation & Demo Script

> **Goal:** Don't just tell the class about cloud computing — let Sir Moiz and the entire room **watch an ephemeral AWS Fargate Linux container boot from `$0/hr` idle, drive a real Chrome browser live on the projector, pause to ask Sir Moiz for a decision, build a live HTTPS site for CS471 on the spot, and shut right back down to `$0/hr` idle.**

---

## Pre-Demo Setup (T − 5 Minutes Before Presenting)

1. **Open 4 browser tabs side by side** on the projector laptop:
   - **Tab 1:** Strata Live Control Plane — `https://jlzju9qnkg.execute-api.us-west-2.amazonaws.com/dashboard`
   - **Tab 2:** Telegram Web / Desktop logged into **`@Strataabot`**
   - **Tab 3:** AWS Console (`us-west-2` Oregon) -> **Step Functions** -> `strata-task-workflow`
   - **Tab 4:** AWS Console (`us-west-2` Oregon) -> **CloudWatch** -> **Dashboards** -> `strata-dashboard`
2. **Pre-warm Lambda (`T − 2 min`):** Send `/status` and `/cost` to `@Strataabot` so Lambdas are warm (`< 300ms` response).
3. **Verify `$0/hr` idle proof** (keep terminal ready):
   ```powershell
   aws ecs list-tasks --cluster strata-cluster --desired-status RUNNING --profile strata --region us-west-2
   ```
   *(Shows `[]` — zero servers running!)*
4. **Have a 2-minute backup screen recording ready** in case campus Wi-Fi drops.

---

## The 5-Minute Live Show

### Act 1 (0:00 – 0:40) | The Hook: Zero-Idle Cloud Architecture
- Show **Tab 1 (`/dashboard`)** and the terminal output `taskArns: []`.
- **Say:**
  > *"Most AI agent demos run on an always-on EC2 server or laptop. Right now, Strata has **zero running servers** and **zero NAT Gateways** — it costs **$0.00/hour** while idle. Every single task spins up a fresh, isolated AWS Fargate container in Oregon, executes in real time, and destroys itself the second it finishes."*

---

### Act 2 (0:40 – 2:10) | THE CROWD-SHOCKER: Live Cloud Browser + Audience Decision (S1 + Muse Mode)
- Switch to **Tab 2 (Telegram)** and paste this prompt into `@Strataabot`:
  > `Go to https://www.saucedemo.com, log in with standard_user / secret_sauce, find the $15.99 t-shirt, and buy it for Sir Moiz (postal code 44000). If there are multiple $15.99 shirts, stop and ask me which one I want before adding to cart.`
- **IMMEDIATELY** click the **`Watch Live Browser`** button on Telegram's `"Strata queued task..."` reply!
- While Fargate boots (~60s), point briefly at **Tab 3 (Step Functions)** showing `RunAgent (ecs:runTask.sync)` spinning live, then switch right back to the **Live Browser tab** so everyone watches Chrome open `saucedemo.com`, type `standard_user`, click Login, and scan the products live!
- **THE WOW MOMENT:** Strata detects **two `$15.99` shirts**, automatically **pauses**, sends a **live photo of the store** into Telegram, and pops up the amber decision banner:
  > *"There are two $15.99 t-shirts: 1. Sauce Labs Bolt T-Shirt (Black) · 2. Test.allTheThings() T-Shirt (Red). Which one would you like to buy?"*
- **Turn to Sir Moiz / the class and ask:** *"Sir, Black or Red?"*
- Type whatever Sir Moiz chooses directly in Telegram plain text (e.g., `the red one` — **no `/reply` needed!**) OR inside the Live Browser banner!
- **Watch LIVE on the projector** as Strata adds Sir Moiz's chosen shirt to cart, fills `Sir Moiz / 44000`, clicks Finish, hits `Checkout: Complete!`, and drops the crisp proof screenshot into Telegram with zero ugly URLs (`~$0.0003` total Fargate cost!).

---

### Act 3 (2:10 – 3:25) | Live Autonomous Web App Build & Instant HTTPS Publish (S2)
- While Act 2's applause settles, send this personalized prompt to `@Strataabot`:
  > `Build a sleek dark-mode landing page for CS471 Cloud Computing at NUTECH Islamabad taught by Sir Moiz, with a hero section, 3 cards explaining Serverless, Ephemeral Containers, and Zero-Idle Cost, and an interactive JavaScript AWS Fargate cost estimator slider, then publish it and send me the live URL.`
- Tap **`Watch Live Browser`** or switch to **Tab 1 (`/dashboard`)** to show the new `RUNNING` row.
- When Strata finishes, tap the **`Open Live Website`** inline button directly in Telegram — a live HTTPS website built from scratch for **Sir Moiz's CS471 class** opens from **private S3 (`BLOCK_ALL`)** via API Gateway `GET /sites/{task_id}/index.html`! Drag the interactive JS cost slider live!

---

### Act 4 (3:25 – 4:15) | Data Scraping to Real Excel `.xlsx` (S3) + Scheduled Cloud Monitor (S4)
- *(To stay strictly under 5 minutes without waiting for a 3rd Fargate cold start, pre-run S3 right before class OR kick it off right here if you have 2 extra minutes!)*
  - **S3 Prompt:** `On https://books.toscrape.com open the Travel category. Compare all books on page 1 by price and rating, build an Excel spreadsheet with a script (sorted by rating then price), and send it to me.`
  - Click the real `.xlsx` document delivered straight into Telegram chat and open it in Excel to show sorted Travel books!
- **S4 Live Cron Demo (15 seconds):**
  - Send `/schedule 08:00 Open https://books.toscrape.com, check the price of "A Light in the Attic", compare with kv key light_price, save the new price, and report any change.`
  - Send `/schedules` to prove the **EventBridge Scheduler (`Asia/Karachi`)** rule is live, then `/unschedule <id>` to clean it up, and `/cost` to show live daily spend (`< $0.01`).

---

### Act 5 (4:15 – 5:00) | Engineering Rigor, Quota Pivots & Back to `$0/hr` Idle
- Flash **3 tabs (10 seconds each):**
  1. **Tab 3 (Step Functions):** Green execution graph (`MarkRunning -> RunAgent -> NotifySuccess -> MarkDone`, `Catch -> MarkFailed -> NotifyFailed`).
  2. **Tab 4 (CloudWatch `strata-dashboard`):** Live `Strata/TaskDuration`, `TaskSuccess`, `ToolCalls`, `TaskCostUSD` EMF graphs + SNS email alarms.
  3. **GitHub (`Waleed-Khalid-dev/strata`):** `24/24` `pytest` CI/CD green + `100%` (12/12) S1–S4 benchmark chart + real-world cloud pivots (Bedrock/AgentCore/CloudFront/CodeBuild `0.0` quotas solved via Fargate, Gemini, API Gateway S3 proxy, and GitHub Actions).
- **Final mic-drop command in terminal:**
  ```powershell
  aws ecs list-tasks --cluster strata-cluster --desired-status RUNNING --profile strata --region us-west-2
  ```
  > *"Zero running containers. Back to `$0.00/hour` idle. Thank you — happy to take any questions!"*

---

## Optional Bonus Flex (If Sir Moiz Asks About Manual Browser Login / CAPTCHA Takeover)
Send:
> `Open https://www.saucedemo.com, stop on the login page and let me take over the live browser to log in manually, then tell me the 3 most expensive items.`
Click **`Watch & Take Over Live Browser`** -> click the username box live on the projector, type `standard_user`, click password, type `secret_sauce`, click Login -> click **`Hand Back to Agent`** -> Strata reads the logged-in page and returns the 3 most expensive items!

---

## Post-Grading Teardown Plan (Guarantees `$0.00` Ongoing Bill)

> **Do NOT run this before Sir Moiz grades the project!**

1. Check `/schedules` in Telegram and `/unschedule <id>` any active schedules.
2. Destroy all 5 CDK stacks:
   ```powershell
   cd D:\[Project]\Strata\infra
   cdk destroy --all --force --profile strata
   ```
3. Clean up any retained resources so monthly cost drops from `$0.87/mo` to `$0.00/mo`:
   ```powershell
   aws ecr delete-repository --repository-name strata-agent --force --profile strata --region us-west-2
   aws secretsmanager delete-secret --secret-id strata/telegram --force-delete-without-recovery --profile strata --region us-west-2
   aws secretsmanager delete-secret --secret-id strata/llm --force-delete-without-recovery --profile strata --region us-west-2
   ```
4. Verify `$0.00/day` in AWS Cost Explorer 48 hours later.
