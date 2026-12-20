import contextlib
import sys
from typing import Literal

from mcp.server.mcpserver import MCPServer

from agent.labels import ISSUES
from agent.tools import sql, vector
from agent.tools.draft_tools import MAX_K

mcp = MCPServer("complaints-copilot")


@mcp.tool()
def search_cases(query: str, k: int = 3, exclude_complaint_id: str | None = None) -> list[dict]:
    """Find past credit card complaints similar to the query text. Returns up to 5 cases
    with id, issue, company, similarity score and a snippet."""
    exclude = int(exclude_complaint_id) if exclude_complaint_id and exclude_complaint_id.isdigit() else None
    with contextlib.redirect_stdout(sys.stderr):
        return vector.search(query, k=max(1, min(k, MAX_K)), exclude_id=exclude)


@mcp.tool()
def get_stats(issue: Literal[ISSUES], complaint_id: str) -> dict:
    """6-month statistics for one CFPB issue at the company of the given complaint:
    volume, recent vs prior 3 months, and the monetary relief rate."""
    if issue not in ISSUES or not complaint_id.isdigit():
        return {"error": "use a CFPB issue category and a numeric complaint_id"}
    with contextlib.redirect_stdout(sys.stderr):
        complaint = sql.get_complaint(int(complaint_id))
        if complaint is None:
            return {"error": f"complaint {complaint_id} not found"}
        return sql.get_stats(issue, complaint["company"])


if __name__ == "__main__":
    mcp.run(transport="stdio")