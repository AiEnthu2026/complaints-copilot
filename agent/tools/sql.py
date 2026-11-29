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


def get_stats(issue: str, company: str) -> dict[str, float]:
    with sql.connect(server_hostname=config.DBX_HOST,
                     http_path=config.DBX_HTTP_PATH,
                     access_token=config.DBX_TOKEN) as conn:
        with conn.cursor() as cur:
            cur.execute(STATS_SQL, {"issue": issue, "company": company})
            row = cur.fetchone()
    return {k: float(v or 0) for k, v in row.asDict().items()}