# Strata Documentation Index

Everything needed to understand, present, or audit the **Strata** CS471 Cloud Computing project lives in this `docs/` folder.

## File Guide

| File | Purpose | When to read it |
|---|---|---|
| [COMPLETE_PROJECT_GUIDE.md](COMPLETE_PROJECT_GUIDE.md) | **Master Head-to-Tail Project Bible & Viva Defense Guide.** Single self-contained reference covering all 15 AWS services, secrets/security, every request lifecycle (including Muse-style Live Browser Takeover), codebase map, all 10 engineering pivots, benchmarks, and 18 viva Q&A answers. | **Start here** for presentation/viva prep or to upload to an LLM for a complete explanation. |
| [REDEPLOY.md](REDEPLOY.md) | **Redeploy & Relaunch Runbook.** Exact copy-paste AI agent prompt + step-by-step CLI guide to rebuild Strata from `$0` clean state in ~10 minutes (and tear it back down cleanly). | Read this whenever you want to relaunch Strata in the future. |
| [ROADMAP.md](ROADMAP.md) | **Master technical specification & phase plan.** Contains the architecture diagram, fixed design decisions, working agreement, phase 0–11 steps, troubleshooting playbook, and cut line. | Read this to understand *what* Strata is and *how* every phase is structured. |
| [PROGRESS.md](PROGRESS.md) | **Live status dashboard.** One-page snapshot of completed phases, current step, hours spent, and active blockers. | Read this first for a 10-second status check. |
| [DECISIONS.md](DECISIONS.md) | **Architecture Decision Record (ADR) log.** Every deviation from the original plan (e.g., `us-east-1` -> `us-west-2`, AgentCore -> ephemeral ECS Fargate, Bedrock Nova -> Gemini 3.5 Flash-Lite) with date, reason, and evidence. | Read this to explain *why* architectural choices and pivots were made. |
| [timeline.md](timeline.md) | **Chronological engineering diary.** Day-by-day record of what was built, every real error hit (IPv6 PyPI timeout, IAM policy missing, AWS `0.0` quotas, Dec 9 Support denial, pytest `[Project]` path bug), how it was diagnosed, and how it was fixed. | Read this for the full story from Day 1 to completion (ideal for viva prep or onboarding a teammate). |
| [implementation_plan.md](implementation_plan.md) | **Initial approved design blueprint** created from the Phase 0 requirements interview (with header notes linking to subsequent pivots). | Reference for the original baseline before AWS quota pivots. |
| [proposals/](proposals/) | Original course proposal `.docx` files submitted to Sir Moiz (4-week and 4-day versions). | Reference when aligning the final report and demo with the submitted proposal. |
| [architecture.md](architecture.md) | **Live `us-west-2` system architecture.** Full Mermaid diagram and summary of the 5 CDK stacks, zero-idle design, and quota pivots. | Read this for architecture overview and report diagrams. |
| [demo-script.md](demo-script.md) | **5-minute live demo script & teardown plan.** Exact prompts, pre-demo checklist, walkthrough timings, and `$0` post-grading teardown commands. | Read this before the live presentation and before final teardown. |
| [report/](report/) | **Final CS471 report & evaluation artifacts:** [`report_draft.md`](report/report_draft.md), [`eval_summary.md`](report/eval_summary.md), and [`eval_charts.png`](report/eval_charts.png). | Used for final course submission and grading. |

## Explaining the Entire Project with an LLM

To get a complete walkthrough or viva-ready explanation at any time, upload or paste `docs/ROADMAP.md`, `docs/DECISIONS.md`, `docs/PROGRESS.md`, and `docs/timeline.md` into an LLM with:

> *"Read `ROADMAP.md`, `DECISIONS.md`, `PROGRESS.md`, and `timeline.md`. Explain the Strata architecture, how every AWS service fits together, every real-world cloud challenge we hit and how we solved it, and what is currently completed vs remaining."*
