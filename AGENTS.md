# Strata: agent instructions
- The source of truth is ROADMAP.md. Follow section 0 (working agreement). Update PROGRESS.md after every step.
- Python 3.12, AWS CDK (Python), region us-east-1, resource prefix `strata-`, AWS profile `strata`.
- Public GitHub repo: never commit `.bedrock_agentcore.yaml`, AWS Account IDs, runtime ARNs, or secrets.
- Terminal commands that create/change/delete AWS resources require explicit user approval. Never create NAT Gateways.
- Never print, request or commit secrets (bot token, access keys). Secrets live in AWS Secrets Manager.
- Verify AWS APIs/CLI flags/CDK constructs in current docs before use; log deviations in DECISIONS.md.
- Every step ends with an acceptance test and evidence. Commit after each step: `phaseN.step: message`.
- Always close/stop AgentCore Browser and Code Interpreter sessions in `finally`.
- Tests: `pytest`; infra check: `cdk synth`.
