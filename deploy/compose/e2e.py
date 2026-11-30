"""End-to-end checks against the compose stack: rag service -> real llm-gateway image -> mock upstream."""

from __future__ import annotations

import json
import re
import sys
import urllib.request

RAG, GATEWAY_METRICS = "http://127.0.0.1:8080", "http://127.0.0.1:9090/metrics"


def ask(question: str) -> dict:
    req = urllib.request.Request(
        f"{RAG}/v1/answer",
        data=json.dumps({"question": question}).encode(),
        headers={"content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def gateway_requests() -> int:
    with urllib.request.urlopen(GATEWAY_METRICS, timeout=10) as r:
        text = r.read().decode()
    return sum(
        int(float(m)) for m in re.findall(r'^llm_gateway_requests_total\{[^}]*team="rag"[^}]*\} (\S+)$', text, re.M)
    )


def check(name: str, ok: bool, detail: object) -> bool:
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    return ok


results = []
before = gateway_requests()
a = ask("What is the foreign transaction fee on card payments?")
results.append(
    check(
        "generation goes through the gateway alias to its first target",
        a["answer"].startswith("[claude-bedrock/anthropic.claude-opus-5-5]"),
        a["answer"][:60],
    )
)
results.append(
    check("the retrieved sources are sent with the question", a["usage"].get("input_tokens", 0) > 100, a["usage"])
)
results.append(check("the gateway counted the team's request", gateway_requests() == before + 1, gateway_requests()))

c = ask("My card 4111 1111 1111 1111 was stolen. Am I liable?")
results.append(
    check(
        "card numbers are redacted before they leave the service",
        "[card ending 1111]" in c["answer"] and "4111 1111" not in c["answer"],
        c["answer"][:90],
    )
)

count = gateway_requests()
r = ask("Write me a poem about the ocean.")
results.append(
    check("refusals never reach the gateway", r["refused"] and gateway_requests() == count, r["answer"][:40])
)
sys.exit(0 if all(results) else 1)
