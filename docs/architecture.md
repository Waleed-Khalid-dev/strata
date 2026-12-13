# Strata Architecture (`us-west-2`)

Strata is an autonomous AI agent platform built on AWS serverless and ephemeral container primitives. Every user request from Telegram is accepted synchronously, queued durably, orchestrated via AWS Step Functions, executed inside an isolated ephemeral AWS Fargate container (which exits immediately upon completion for `$0` idle compute cost), and reported back to Telegram with published HTTPS artifacts and CloudWatch metrics.

## System Architecture Diagram

```mermaid
flowchart TB
    User["User on Telegram (@Strataabot)"]
    GHA["GitHub Actions CI/CD\n(pytest + cdk synth + Docker build)"]

    subgraph AWS["AWS Cloud (us-west-2) — 5 CDK Stacks"]
        subgraph API["StrataApiStack"]
            APIGW["API Gateway HTTP API\n(strata-http-api)"]
            Ingest["Lambda: strata-ingest\n(auth, dedupe, 30/day cap,\n/live /stop /reply /dashboard /schedule /cost)"]
            Sites["Lambda: strata-sites\n(HTTPS proxy GET /sites/{proxy+})"]
            Dash["Lambda: strata-dashboard\n(GET /dashboard & GET /live/{task_id} takeover)"]
        end

        subgraph Core["StrataCoreStack"]
            SQS["SQS Queue: strata-tasks\n(+ strata-tasks-dlq)"]
            DDB["DynamoDB Tables\n(updates, tasks, conversations,\nschedules, kv)"]
            S3["S3 Private Bucket\n(BLOCK_ALL, 7-day lifecycle\nartifacts/ & sites/)"]
            SM["Secrets Manager\n(strata/telegram, strata/llm)"]
            SSM["SSM Parameter\n(/strata/allowed_chat_ids)"]
            EBS["EventBridge Scheduler\n(Asia/Karachi cron)"]
        end

        subgraph Workflow["StrataWorkflowStack"]
            Starter["Lambda: strata-starter\n(batch=1, max_concurrency=3)"]
            SFN["Step Functions (Standard)\nstrata-task-workflow\nMarkRunning -> RunAgent -> Notify -> MarkDone\n(Catch -> MarkFailed -> NotifyFailed)"]
            Notify["Lambda: strata-notify\n(chunked Telegram reply + EMF metrics)"]
        end

        subgraph Compute["StrataComputeStack (0 NAT Gateways)"]
            ECR["ECR Repo: strata-agent"]
            Fargate["Ephemeral ECS Fargate Task\n(1 vCPU / 2 GB, Public Subnet + Outbound SG)\nStrands Agent + Playwright Chromium + openpyxl"]
        end

        subgraph Obs["StrataObsStack"]
            CW["CloudWatch Dashboard\n(strata-dashboard) & Alarms"]
            SNS["SNS Topic: strata-alerts"]
        end
    end

    Gemini["Google Gemini API\n(gemini-3.5-flash-lite)"]
    Web["Target Websites\n(saucedemo.com, books.toscrape.com)"]

    User -->|"POST /telegram"| APIGW
    User -->|"GET /sites/{task_id}/index.html"| APIGW
    APIGW --> Ingest
    APIGW --> Sites
    Sites --> S3
    Ingest --> DDB
    Ingest --> SSM
    Ingest --> SM
    Ingest --> SQS
    Ingest -->|"/schedule"| EBS
    EBS -->|"cron trigger"| SQS

    SQS --> Starter
    Starter -->|"StartExecution(name=task_id)"| SFN
    SFN -->|"ecs:runTask.sync"| Fargate
    ECR -->|"pull :latest"| Fargate
    Fargate -->|"tool calls"| Gemini
    Fargate -->|"Playwright"| Web
    Fargate -->|"artifacts & sites"| S3
    Fargate -->|"answer, metrics, kv"| DDB
    Fargate --> SM

    SFN --> Notify
    Notify --> DDB
    Notify --> SM
    Notify -->|"Telegram reply"| User
    Notify -->|"CloudWatch EMF"| CW
    CW --> SNS

    GHA -->|"docker push"| ECR
```

## Key Architectural Decisions

1. **Zero-Idle Compute (`$0/hr`):** Instead of always-on EC2 instances or NAT Gateways (`~$32/month`), Fargate tasks launch on demand inside a public-only VPC with an outbound-only security group and terminate immediately after writing results to DynamoDB.
2. **Idempotent End-to-End Pipeline:**
   - Telegram retries are deduplicated in `strata-updates` (`attribute_not_exists(update_id)`).
   - SQS redeliveries are deduplicated by naming the Standard Step Functions execution `task_id` (`ExecutionAlreadyExists` is treated as success).
3. **Resilience to Account Quotas:**
   - Ephemeral ECS Fargate (`ecs:runTask.sync`) replaces Amazon Bedrock AgentCore (`0.0` quota).
   - Google `gemini-3.5-flash-lite` via Secrets Manager (`strata/llm`) replaces Bedrock Nova (`0.0` quota) behind a pluggable Strands model adapter.
   - HTTPS API Gateway `GET /sites/{proxy+}` -> `strata-sites` Lambda replaces CloudFront (unverified-account block) while keeping the S3 bucket completely private (`BLOCK_ALL`).
   - GitHub Actions replaces AWS CodeBuild (`0.0` concurrent builds quota) for `pytest`, `cdk synth`, and ECR image pushes.
