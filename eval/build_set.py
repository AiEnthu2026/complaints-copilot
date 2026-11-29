import csv
import sys
from pathlib import Path

from agent.tools.sql import _fetchone  # noqa: F401  (ensures config loads)
from databricks import sql

from agent import config

name = sys.argv[1] if len(sys.argv) > 1 else "test"
seed_a, seed_b = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (42, 7)
out = Path(f"eval/{name}_set.csv")


QUERY = f"""
SELECT complaint_id, issue FROM (
  SELECT complaint_id, issue,
         row_number() OVER (PARTITION BY issue ORDER BY hash(complaint_id, {seed_a})) AS rn
  FROM {config.GOLD_TABLE}
) WHERE rn <= 3
UNION ALL
SELECT complaint_id, issue FROM (
  SELECT complaint_id, issue, row_number() OVER (ORDER BY hash(complaint_id, {seed_b})) AS rn
  FROM {config.GOLD_TABLE}
  WHERE issue = 'Problem with a purchase shown on your statement'
) WHERE rn BETWEEN 4 AND 8
"""


def main():
    with sql.connect(server_hostname=config.DBX_HOST, http_path=config.DBX_HTTP_PATH,
                     access_token=config.DBX_TOKEN) as conn, conn.cursor() as cur:
        cur.execute(QUERY)
        rows = cur.fetchall()
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["complaint_id", "true_issue"])
        w.writerows((r.complaint_id, r.issue) for r in rows)
    print(len(rows), "complaints written to", out)


if __name__ == "__main__":
    main()