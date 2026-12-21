# GitHub AI Engine — agent MVP

## Goal

This repository currently builds a **small experimental coding agent**, not a production product and not the final HOSSEINI assistant.

The MVP has one acceptance task: implement `summarize_text` in a synthetic Python fixture. The agent must inspect the starter file, write only `src/text_metrics.py`, run its bounded smoke checks, and pass an independent evaluator.

## What is included

- One small Python tool-calling loop using Cloudflare Workers AI `@cf/zai-org/glm-4.7-flash`.
- Four tools only: list files, read the one allowed source file, write that source file, and run fixed smoke checks.
- One execution in a disposable GitHub-hosted `ubuntu-24.04` VM and an unprivileged container.
- Read-only container root, writable temporary workspace, dropped capabilities, no-new-privileges, and no direct network egress. Model access goes through the local broker and the fixed HTTPS gateway.
- Short-lived GitHub OIDC-issued run token. The agent itself never receives GitHub, Cloudflare, OIDC, or gateway credentials.
- Candidate output is inspected for safe file types and exact scope. The candidate module is evaluated in a separate no-network container; candidate code is not run on the runner host.
- Sanitized result artifacts are retained for seven days.

## What is deliberately not included

No multi-agent roles, dashboard, web UI, persistent memory, production deployment, autonomous pull requests, repository write access, customer data, HOSSEINI application code, or general-purpose shell access.

OpenHands/OpenCode comparison is paused. The current goal is only to prove one complete, bounded coding cycle. We will stop once the MVP passes this task; no additional benchmark families or repeated runs are required.

## Run

After the workflow change is merged into `develop`, open Actions → **Agent MVP single-task test** → Run workflow.

The workflow runs one synthetic task. A successful run must show:
- isolation probe passed;
- agent tool loop completed;
- only `src/text_metrics.py` changed;
- all six independent evaluator tests passed.

A green build or preflight alone is not proof that the agent completed the task. Only the final `AGENT_MVP_ACCEPTANCE_PASS` marker plus the evaluator result counts.

## Current status

The previous three-repetition OpenHands/OpenCode benchmark did not complete: both candidates exhausted the run token budget and produced no safe, scope-compliant output. This MVP replaces that comparison harness as the next practical validation step.
