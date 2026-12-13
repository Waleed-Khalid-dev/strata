# Strata

Autonomous AI Agent Platform on AWS (`us-west-2`, CS471 Cloud Computing Project, NUTECH Islamabad).

Strata receives plain-language tasks via a Telegram bot and executes them inside isolated, ephemeral **AWS ECS Fargate** task sandboxes (Python 3.12, Strands Agents SDK, Playwright Chromium, and isolated `/tmp` shell/file execution) orchestrated by **API Gateway, Lambda, DynamoDB, SQS (+ DLQ), AWS Step Functions (Standard), S3, CloudFront, EventBridge Scheduler, CloudWatch, and CodePipeline/CodeBuild**, powered by **Google Gemini 3.5 Flash-Lite** (`gemini-3.5-flash-lite`, credentials in AWS Secrets Manager).

## Documentation

All project plans, logs, decisions, and proposals live inside [`docs/`](docs/INDEX.md):
- [docs/INDEX.md](docs/INDEX.md) — Guide to every document in the repo
- [docs/ROADMAP.md](docs/ROADMAP.md) — Architecture, working agreement, and phase-by-phase build roadmap
- [docs/PROGRESS.md](docs/PROGRESS.md) — Live phase & step progress tracker
- [docs/DECISIONS.md](docs/DECISIONS.md) — Architectural decisions, pivots, and supporting evidence
- [docs/timeline.md](docs/timeline.md) — Chronological engineering & troubleshooting diary
