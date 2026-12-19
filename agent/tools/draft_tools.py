from typing import Literal

from langchain_core.tools import tool

from agent.labels import ISSUES
from agent.tools import sql, vector

MAX_K = 5


def make_tools(complaint_id: str, company: str) -> list:
    exclude = int(complaint_id) if complaint_id.isdigit() else None

    @tool
    def search_cases(query: str, k: int = 3) -> list[dict]:
        """Find past credit card complaints similar to the query text. Use it when the
        complaint raises a problem the provided cases do not cover. Returns up to 5 cases."""
        return vector.search(query, k=max(1, min(k, MAX_K)), exclude_id=exclude)

    @tool
    def get_stats(issue: Literal[ISSUES]) -> dict:
        """Get 6-month complaint statistics for this complaint's company and one CFPB
        issue: volume, recent vs prior 3 months, and the monetary relief rate."""
        if issue not in ISSUES:
            return {"error": "unknown issue; use one of the CFPB categories"}
        return sql.get_stats(issue, company)

    return [search_cases, get_stats]