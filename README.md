# Strata

Autonomous AI Agent Platform on AWS (`us-west-2`, CS471 Cloud Computing Project, NUTECH Islamabad).

Strata receives plain-language tasks via a Telegram bot and executes them inside isolated, ephemeral AWS ECS Fargate task sandboxes (Python 3.12, Strands Agents SDK, Playwright Chromium, and shell/file execution) orchestrated by API Gateway, SQS, Lambda, DynamoDB, and AWS Step Functions (Standard), using Amazon Nova 2 Lite via the Amazon Bedrock Converse API.

> Build in progress. Follow [ROADMAP.md](ROADMAP.md) for the full architecture and phase plan, and [timeline.md](timeline.md) for the engineering log.
