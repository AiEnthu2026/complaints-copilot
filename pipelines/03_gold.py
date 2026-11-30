# Databricks notebook source
# MAGIC %md
# MAGIC Gold (credit card, with narrative, window set by narrative coverage)

# COMMAND ----------

dbutils.widgets.text("window_months", "15")
dbutils.widgets.text("min_narrative_share", "0.1")

# COMMAND ----------
# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE dev.complaints.gold_cc_complaints AS
# MAGIC WITH coverage AS (
# MAGIC   SELECT date_trunc('month', date_received) AS month,
# MAGIC          avg(CASE WHEN narrative IS NOT NULL THEN 1.0 ELSE 0 END) AS share
# MAGIC   FROM dev.complaints.silver_complaints
# MAGIC   WHERE product LIKE 'Credit card%'
# MAGIC   GROUP BY month
# MAGIC ),
# MAGIC window_end AS (
# MAGIC   SELECT max(month) AS end_month FROM coverage WHERE share >= CAST(:min_narrative_share AS DOUBLE)
# MAGIC )
# MAGIC SELECT s.complaint_id, s.date_received, s.product, s.sub_product, s.issue, s.sub_issue,
# MAGIC        s.narrative, s.company, s.state, s.tags, s.company_response, s.timely_response
# MAGIC FROM dev.complaints.silver_complaints s
# MAGIC CROSS JOIN window_end w
# MAGIC WHERE s.product LIKE 'Credit card%'
# MAGIC   AND s.narrative IS NOT NULL
# MAGIC   AND s.date_received >= add_months(w.end_month, 1 - CAST(:window_months AS INT))
# MAGIC   AND s.date_received <  add_months(w.end_month, 1);

# COMMAND ----------

r = spark.sql("""
    SELECT count(*) AS rows, count_if(narrative IS NULL) AS no_text,
           min(date_received) AS first_day, max(date_received) AS last_day
    FROM dev.complaints.gold_cc_complaints
""").first()
assert r.rows > 0 and r.no_text == 0, r
print(r)