# Strata: agent instructions
- The source of truth is ROADMAP.md. Follow section 0 (working agreement). Update PROGRESS.md after every step.
- Python 3.12, AWS CDK (Python), region us-west-2, resource prefix `strata-`, AWS profile `strata`.
- Public GitHub repo: never commit `.bedrock_agentcore.yaml`, AWS Account IDs, runtime ARNs, or secrets.
- Terminal commands that create/change/delete AWS resources require explicit user approval. Never create NAT Gateways or always-on EC2/Fargate services.
- Never print, request or commit secrets (bot token, access keys). Secrets live in AWS Secrets Manager.
- Verify AWS APIs/CLI flags/CDK constructs in current docs before use; log deviations in DECISIONS.md.
- Every step ends with an acceptance test and evidence. Commit after each step: `phaseN.step: message`.
- Always close Playwright browsers/pages in `finally` and ensure ephemeral Fargate tasks exit cleanly on completion or timeout.
- Tests: `pytest`; infra check: `cdk synth`.
