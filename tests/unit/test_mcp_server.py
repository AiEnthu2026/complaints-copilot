from agent import mcp_server


def test_mcp_get_stats_rejects_bad_input():
    assert "error" in mcp_server.get_stats("Pizza", "1")
    assert "error" in mcp_server.get_stats("Fees or interest", "abc")


def test_mcp_search_clamps_k(monkeypatch):
    seen = {}
    monkeypatch.setattr(mcp_server.vector, "search", lambda q, k, exclude_id: seen.update(k=k) or [])
    mcp_server.search_cases("fee", k=500)
    assert seen["k"] == 5