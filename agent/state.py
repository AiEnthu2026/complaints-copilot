import operator
from typing import Annotated, Literal, Required, TypedDict


class SimilarCase(TypedDict):
    complaint_id: str
    product: str
    issue: str
    score: float
    company: str
    snippet: str


class AgentState(TypedDict, total=False):
    complaint_id: Required[str]
    narrative: Required[str]
    company: Required[str]
    run_id: str
    tags: list[str]
    started_at: float
    source: str

    product: str
    issue: str
    fraud_suspected: bool
    legal_claim: bool
    confidence: float

    similar_cases: list[SimilarCase]
    stats: dict[str, float]
    extra_stats: dict[str, dict[str, float]]

    decision: Literal["draft", "escalate", "refuse"]
    reason: str
    draft: str
    reviewer_note: str
    cited_ids: list[str]
    check_passed: bool
    checked_at: float
    check_notes: str
    compliance_issues: list[str]
    citation_findings: list[str]
    failures: int

    tokens: Annotated[int, operator.add]
    
    review: Literal["approved", "edited", "rejected"]
    review_comment: str