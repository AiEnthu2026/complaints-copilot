from agent import nodes


def case(cid, company="ACME BANK"):
    return {"complaint_id": cid, "product": "Credit card", "issue": "Fees or interest",
            "score": 0.7, "company": company, "snippet": f"text {cid}"}


def test_citations_all_known_pass():
    state = {"similar_cases": [case("1"), case("2")], "cited_ids": ["1"], "draft": "We will review."}
    assert nodes.citation_issues(state) == []


def test_unknown_citation_flagged():
    state = {"similar_cases": [case("1")], "cited_ids": ["99"], "draft": ""}
    assert nodes.citation_issues(state) == ["cited unknown case 99"]


def test_case_id_in_customer_reply_flagged():
    state = {"similar_cases": [case("123")], "cited_ids": [], "draft": "Like case 123, we..."}
    assert nodes.citation_issues(state) == ["customer reply mentions case 123"]


def test_context_includes_ids_companies_and_stats():
    state = {"similar_cases": [case("1", "BANK A")],
             "stats": {"similar_6m": 40.0, "monetary_relief_pct": 0.25}}
    text = nodes._context(state)
    assert "[1]" in text and "BANK A" in text
    assert "40 similar complaints" in text and "25%" in text