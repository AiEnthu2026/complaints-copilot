import os
import time
import uuid
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from langgraph.types import Command
from pydantic import BaseModel, Field, model_validator

from agent import checkpoint, config
from agent.graph import build
from agent.tools.sql import get_complaint
from api.auth import require


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not (config.ENTRA_TENANT_ID and config.ENTRA_CLIENT_ID):
        raise RuntimeError("ENTRA_TENANT_ID and ENTRA_CLIENT_ID must be set")
    with checkpoint.saver() as saver:
        app.state.graph = build(checkpointer=saver, human_review_enabled=True)
        yield


app = FastAPI(title="Complaints Copilot", lifespan=lifespan)


def get_graph(request: Request):
    return request.app.state.graph


def get_loader():
    return get_complaint


class RunResult(BaseModel):
    run_id: str
    status: Literal["pending_review", "completed"]
    issue: str | None = None
    decision: str | None = None
    reason: str | None = None
    review: str | None = None


class RunStatus(RunResult):
    pending: dict | None = None


class Review(BaseModel):
    action: Literal["approve", "edit", "reject"]
    draft: str | None = Field(None, max_length=4000)
    comment: str = Field("", max_length=1000)

    @model_validator(mode="after")
    def check_action(self):
        if self.action == "edit" and not self.draft:
            raise ValueError("edit requires a draft")
        if self.action == "reject" and not self.comment.strip():
            raise ValueError("reject requires a comment")
        return self


def _config(run_id: str) -> dict:
    return {"configurable": {"thread_id": run_id}}


def _pending(graph, run_id: str):
    snap = graph.get_state(_config(run_id))
    if not snap.values:
        raise HTTPException(404, "run not found")
    return snap, [i.value for t in snap.tasks for i in t.interrupts]


def _result(run_id: str, state: dict) -> RunResult:
    status = "pending_review" if "__interrupt__" in state else "completed"
    return RunResult(run_id=run_id, status=status, issue=state.get("issue"), decision=state.get("decision"),
                     reason=state.get("reason"), review=state.get("review"))


@app.get("/health")
def health():
    return {"status": "ok", "version": os.environ.get("APP_VERSION", "dev")}


@app.post("/complaints/{complaint_id}/runs", response_model=RunResult, dependencies=[Depends(require("Runs.Start"))])
def start_run(complaint_id: int, graph=Depends(get_graph), load=Depends(get_loader)):
    complaint = load(complaint_id)
    if complaint is None:
        raise HTTPException(404, "complaint not found")
    complaint.pop("true_issue", None)
    run_id = str(uuid.uuid4())
    state = graph.invoke({**complaint, "run_id": run_id, "started_at": time.time(), "source": "api"},
                         _config(run_id))
    return _result(run_id, state)


@app.get("/runs/{run_id}", response_model=RunStatus,
         dependencies=[Depends(require("Runs.Start", "Drafts.Approve"))])
def get_run(run_id: str, graph=Depends(get_graph)):
    snap, pending = _pending(graph, run_id)
    v = snap.values
    return RunStatus(run_id=run_id, status="pending_review" if pending else "completed", issue=v.get("issue"),
                     decision=v.get("decision"), reason=v.get("reason"), review=v.get("review"),
                     pending=pending[0] if pending else None)


@app.post("/runs/{run_id}/review", response_model=RunResult, dependencies=[Depends(require("Drafts.Approve"))])
def review(run_id: str, body: Review, graph=Depends(get_graph)):
    _, pending = _pending(graph, run_id)
    if not pending:
        raise HTTPException(409, "run is not awaiting review")
    state = graph.invoke(Command(resume=body.model_dump(exclude_none=True)), _config(run_id))
    return _result(run_id, state)