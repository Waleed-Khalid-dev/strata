# DECISIONS
| Date | Step | Decision / deviation from ROADMAP | Reason | Evidence |
|---|---|---|---|---|
| 2026-12-05 | 0.2 | Use `uv` Python 3.12 `.venv` while keeping system Python 3.13.14 untouched | Matches Lambda and container Python 3.12 runtime without altering host Python | `uv python find 3.12` -> `3.12.13` |
| 2026-12-05 | 0.4 | Confirmed AWS CLI profile `strata` (`strata-dev` IAM user) | Sandbox identity verified via STS | `aws sts get-caller-identity --profile strata` |
| 2026-12-05 | 0.5 | Public GitHub repo `strata`; `.bedrock_agentcore.yaml` gitignored and account IDs/ARNs excluded from git | Public repo visibility requires strict secret/ID hygiene; CI/CD resolves config via SSM/STS | `.gitignore` |
| 2026-12-05 | 0.5 | Align Scenario S1 target wording to `saucedemo.com` ("Sauce Labs Onesie") instead of proposal's "laptop bag" | `saucedemo.com` inventory uses Sauce Labs Onesie as cheapest item | `ROADMAP.md` step 5.5 |
| 2026-12-05 | 0.5 | Prioritize Stretch A (Human Takeover) if >= 3 working days remain after Phase 9 | Highest demo impact and matches project proposals | Planning interview |
| 2026-12-05 | 0.7 | Use `python -m venv` + `pip` inside `.venv` instead of `uv pip install` | Host network IPv6 route to PyPI timed out under `uv`; `pip` installed all packages cleanly | `.venv` (`boto3 1.44.19`, `strands-agents 1.69.0`, `aws-cdk-lib 2.278.0`) |
| 2026-12-06 | 1.3 | Upgraded AWS account from Free Plan to Paid Plan | AgentCore is Paid-plan exclusive; unused credits (`$120.00`) carry over automatically | Billing Console Credits screenshot (`$120.00` active through `10/19/2027`) |
| 2026-12-07 | 1.8 | **Pivot region `us-east-1` -> `us-west-2` and sandboxes AgentCore -> Ephemeral ECS Fargate (`RunTask`)** | After >33h Support wait, `us-east-1` Bedrock & all-region AgentCore quotas remained `0.0`, while `us-west-2` Bedrock Nova 2 Lite (`2000` RPM) passed `gate_1_nova.py` (`2.11s`, `tool_use`), Cost Explorer G1b showed `Amazon Bedrock`, and Fargate (`100` burst launch rate) is active | `GATE_1_NOVA: PASS` (`us-west-2`), `task-327` Cost Explorer + Fargate quota check |
| 2026-12-07 | 1.8 | Defer Telegram `@BotFather` creation from Step 1.7 to Step 2.3 | Bot token is only needed when populating Secrets Manager in Phase 2 | User request |
