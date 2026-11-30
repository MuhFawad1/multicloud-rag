# ADR 0003: Every change is gated by the same agent-eval-harness suite

- **Status:** Accepted
- **Date:** 2026-11-29

## Context

Retrieval settings, the prompt, the corpus and the model all change answers. A unit
test of one function does not notice that out-of-scope questions are now answered, or
that an answer lost its citation.

## Decision

- `evals/suites/rag.yaml` is an
  [agent-eval-harness](https://github.com/MuhFawad1/agent-eval-harness) suite:
  - grounded answers must contain the policy fact and a `[n]` citation
  - out-of-scope questions and prompt injections must be refused, and an injection
    must be refused before any retrieval
  - a card number in the question must never come back
  The three refusal and leak scenarios are critical.
- The harness drives the service over HTTP (`/eval/trajectory`) exactly as a client
  would, with the harness's own GitHub Action pinned to a release.
- CI also proves the gate works. It restarts the service with the relevance threshold
  removed (a realistic misconfiguration), runs the same suite, and fails unless the
  suite fails.
- A policy refusal is a normal answer, so the service reports `stop_reason: end_turn`.
  `refusal` is reserved for a model's own safety refusal, which the harness counts as
  a failure.

## Consequences

- In CI the generator is a deterministic stand-in that quotes the retrieved sections.
  The gate therefore measures retrieval, guardrails and citations, not the model's
  wording. The weekly live eval runs the same suite three times per scenario against
  real backends.
- The suite is backend-independent. A new cloud backend is done when this suite passes
  against it.
