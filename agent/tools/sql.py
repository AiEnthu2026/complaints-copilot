import mlflow

from databricks import sql

from agent import config

STATS_SQL = f"""
WITH bounds AS (SELECT max(date_received) AS end_day FROM {config.GOLD_TABLE})
SELECT count(*)                                                     AS similar_6m,
       count_if(g.date_received >= add_months(b.end_day, -3))       AS recent_3m,
       count_if(g.date_received <  add_months(b.end_day, -3))       AS prior_3m,
       avg(CASE WHEN g.company_response = 'Closed with monetary relief'
                THEN 1.0 ELSE 0.0 END)                              AS monetary_relief_pct
FROM {config.GOLD_TABLE} g CROSS JOIN bounds b
WHERE g.issue = :issue
  AND g.company = :company
  AND g.date_received >= add_months(b.end_day, -6)
"""


def _fetchone(statement: str, params: dict):
    with sql.connect(server_hostname=config.DBX_HOST,
                     http_path=config.DBX_HTTP_PATH,
                     access_token=config.DBX_TOKEN) as conn:
        with conn.cursor() as cur:
            cur.execute(statement, params)
            return cur.fetchone()


@mlflow.trace(span_type="TOOL")
def get_stats(issue: str, company: str) -> dict[str, float]:
    row = _fetchone(STATS_SQL, {"issue": issue, "company": company})
    return {k: float(v or 0) for k, v in row.asDict().items()}


COMPLAINT_SQL = f"""
SELECT complaint_id, narrative, company, tags, issue
FROM {config.GOLD_TABLE} WHERE complaint_id = :cid
"""


def get_complaint(complaint_id: int) -> dict | None:
    row = _fetchone(COMPLAINT_SQL, {"cid": complaint_id})
    if row is None:
        return None
    d = row.asDict()
    return {"complaint_id": str(d["complaint_id"]), "narrative": d["narrative"],
            "company": d["company"],
            "tags": [t.strip() for t in (d["tags"] or "").split(",") if t.strip()],
            "true_issue": d["issue"]}