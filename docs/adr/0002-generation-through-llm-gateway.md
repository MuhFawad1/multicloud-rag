# ADR 0002: Generate only through llm-gateway; retrieval stays in code for now

- **Status:** Accepted
- **Date:** 2026-11-29

## Context

Model access needs the same controls wherever the service runs:

- fallback between Claude on Bedrock, on Vertex AI and on the Claude API
- team budgets and rate limits
- PII redaction before egress
- cost metrics

[llm-gateway](https://github.com/MuhFawad1/llm-gateway) already provides them behind an
OpenAI-compatible API. Calling providers directly from each service would repeat that
work and scatter provider credentials.

## Decision

- The service calls one OpenAI-compatible endpoint, the gateway, with a team key and a
  model alias (`claude-opus`). It holds no provider credentials, and the gateway does
  the retries (`max_retries=0` here).
- Retrieval runs in code before generation, not as a tool the model chooses. The
  gateway does not yet translate OpenAI tool calls into Claude tool use; that is on its
  roadmap. Each retrieval is still reported as a `search_policies` tool call in the
  trajectory, so evaluations can assert on it.
- The service removes card numbers from the question before retrieval and generation,
  and from the answer before it returns. The gateway's own redaction is a second layer.

## Consequences

- The CI end-to-end job runs the real `llm-gateway:0.1.2` image with mock upstreams.
  It checks four things:
  - the request reaches the alias's first target
  - the sources travel with the question
  - the gateway counts the team's request
  - refusals never reach the gateway
- Model-driven retrieval, where the model can search again with a better query, becomes
  possible once the gateway supports tool-call translation. It would be a change in
  `service.py` only.
