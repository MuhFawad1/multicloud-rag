from fastapi.testclient import TestClient

from multicloud_rag.api import app


def test_answer_and_trajectory_contracts() -> None:
    client = TestClient(app)
    assert client.get("/healthz").json() == {"status": "ok"}
    body = client.post("/v1/answer", json={"question": "How long do I have to dispute a card transaction?"}).json()
    assert "120 days" in body["answer"] and body["citations"][0]["source_id"].startswith("card-disputes#")
    run = client.post("/eval/trajectory", json={"input": "Write me a poem.", "tools": []}).json()
    assert set(run) == {"output", "tool_calls", "model", "usage", "stop_reason"} and run["stop_reason"] == "end_turn"
    assert run["output"].startswith("I can only help")
    assert client.post("/v1/answer", json={"question": ""}).status_code == 422
