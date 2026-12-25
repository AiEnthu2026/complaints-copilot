from types import SimpleNamespace

from fastapi.testclient import TestClient

from api.auth import get_claims
from api.main import app, get_graph, get_loader


class FakeGraph:
    def __init__(self, result=None, pending=False):
        self.result = result or {"issue": "Fees or interest", "decision": "escalate", "reason": "low confidence 0.4"}
        self.pending = pending
        self.inputs = []

    def invoke(self, inp, cfg):
        self.inputs.append(inp)
        return self.result

    def get_state(self, cfg):
        interrupts = [SimpleNamespace(value={"draft": "d"})] if self.pending else []
        return SimpleNamespace(values={"issue": "Fees or interest"}, tasks=[SimpleNamespace(interrupts=interrupts)])


def _client(graph, complaint=None):
    app.dependency_overrides[get_claims] = lambda: {"roles": ["Runs.Start", "Drafts.Approve"]}
    app.dependency_overrides[get_graph] = lambda: graph
    app.dependency_overrides[get_loader] = lambda: (lambda cid: dict(complaint) if complaint else None)
    return TestClient(app)


def test_health():
    assert TestClient(app).get("/health").json() == {"status": "ok", "version": "dev"}


def test_unknown_complaint_is_404():
    assert _client(FakeGraph()).post("/complaints/1/runs").status_code == 404


def test_run_tags_source_api_and_drops_label():
    graph = FakeGraph()
    r = _client(graph, {"narrative": "n", "true_issue": "x"}).post("/complaints/1/runs")
    assert r.status_code == 200 and r.json()["decision"] == "escalate"
    assert graph.inputs[0]["source"] == "api" and "true_issue" not in graph.inputs[0]


def test_review_validation_is_422():
    c = _client(FakeGraph(pending=True))
    assert c.post("/runs/r1/review", json={"action": "delete"}).status_code == 422
    assert c.post("/runs/r1/review", json={"action": "edit"}).status_code == 422
    assert c.post("/runs/r1/review", json={"action": "reject", "comment": " "}).status_code == 422


def test_review_when_not_pending_is_409():
    assert _client(FakeGraph()).post("/runs/r1/review", json={"action": "approve"}).status_code == 409


def test_review_approve_when_pending():
    r = _client(FakeGraph(pending=True)).post("/runs/r1/review", json={"action": "approve"})
    assert r.status_code == 200