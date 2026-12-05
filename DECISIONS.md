# DECISIONS
| Date | Step | Decision / deviation from ROADMAP | Reason | Evidence |
|---|---|---|---|---|
| 2026-12-05 | 0.2 | Use `uv` Python 3.12 `.venv` while keeping system Python 3.13.14 untouched | Matches Lambda and AgentCore Python 3.12 runtime without altering host Python | `uv python find 3.12` -> `3.12.13` |
| 2026-12-05 | 0.4 | Confirmed AWS CLI profile `strata` (`strata-dev` IAM user, `us-east-1`) | Sandbox identity verified via STS | `aws sts get-caller-identity --profile strata` |
| 2026-12-05 | 0.5 | Public GitHub repo `strata`; `.bedrock_agentcore.yaml` gitignored and account IDs/ARNs excluded from git | Public repo visibility requires strict secret/ID hygiene; CI/CD resolves config via SSM/STS | `.gitignore` |
| 2026-12-05 | 0.5 | Align Scenario S1 target wording to `saucedemo.com` ("Sauce Labs Onesie") instead of proposal's "laptop bag" | `saucedemo.com` inventory uses Sauce Labs Onesie as cheapest item | `ROADMAP.md` step 5.5 |
| 2026-12-05 | 0.5 | Prioritize Stretch A (Human Takeover) if >= 3 working days remain after Phase 9 | Highest demo impact and matches project proposals | Planning interview |
