# Databricks notebook source
# MAGIC %md
# MAGIC Silver (typed, empty strings become NULL, latest export wins)

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE dev.complaints.silver_complaints AS
# MAGIC WITH typed AS (
# MAGIC   SELECT CAST(complaint_id AS BIGINT)            AS complaint_id,
# MAGIC          to_date(date_received)                  AS date_received,
# MAGIC          to_date(date_sent_to_company)           AS date_sent_to_company,
# MAGIC          product,
# MAGIC          nullif(sub_product, '')                 AS sub_product,
# MAGIC          issue,
# MAGIC          nullif(sub_issue, '')                   AS sub_issue,
# MAGIC          nullif(trim(narrative), '')             AS narrative,
# MAGIC          nullif(company_public_response, '')     AS company_public_response,
# MAGIC          company,
# MAGIC          nullif(state, '')                       AS state,
# MAGIC          nullif(zip_code, '')                    AS zip_code,
# MAGIC          nullif(tags, '')                        AS tags,
# MAGIC          submitted_via,
# MAGIC          company_response,
# MAGIC          timely_response = 'Yes'                 AS timely_response,
# MAGIC          CAST(regexp_extract(_source_file, 'CCDB_Export_(\\d+)_', 1) AS INT) AS export_no,
# MAGIC          _source_file
# MAGIC   FROM dev.complaints.bronze_complaints
# MAGIC )
# MAGIC SELECT * EXCEPT (rn)
# MAGIC FROM (SELECT *, row_number() OVER (PARTITION BY complaint_id ORDER BY export_no DESC) AS rn FROM typed)
# MAGIC WHERE rn = 1;

# COMMAND ----------

r = spark.sql("""
    SELECT count_if(complaint_id IS NULL)  AS ids,
           count_if(date_received IS NULL) AS dates,
           count_if(export_no IS NULL)     AS exports
    FROM dev.complaints.silver_complaints
""").first()
assert r.ids == r.dates == r.exports == 0, r