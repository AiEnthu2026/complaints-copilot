# Databricks notebook source
CATALOG, SCHEMA = "dev", "complaints"
RAW = f"/Volumes/{CATALOG}/{SCHEMA}/raw"
ZIPS, CSV = f"{RAW}/zips", f"{RAW}/csv"
CHECKPOINT = f"{RAW}/_checkpoints/bronze"
BRONZE = f"{CATALOG}.{SCHEMA}.bronze_complaints"

EXPECTED_HEADER = ("Date received,Product,Sub-product,Issue,Sub-issue,Consumer complaint narrative,"
                   "Company public response,Company,State,ZIP code,Tags,Submitted via,"
                   "Date sent to company,Company response to consumer,Timely response?,Complaint ID")

# COMMAND ----------

import os, shutil, zipfile

os.makedirs(CSV, exist_ok=True)
QUARANTINE = f"{RAW}/quarantine"
STAGING = f"{RAW}/staging"
os.makedirs(QUARANTINE, exist_ok=True)
os.makedirs(STAGING, exist_ok=True)

for name in sorted(os.listdir(ZIPS)):
    if not name.endswith(".zip"):
        continue
    target = f"{CSV}/{name[:-4]}"
    if os.path.exists(target):
        continue
    tmp = f"{STAGING}/{name[:-4]}"
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        with zipfile.ZipFile(f"{ZIPS}/{name}") as z:
            if z.testzip() is not None:
                raise zipfile.BadZipFile("corrupt member")
            z.extractall(tmp)
    except zipfile.BadZipFile as e:
        os.rename(f"{ZIPS}/{name}", f"{QUARANTINE}/{name}")
        print("quarantined", name, e)
        continue

    for f in os.listdir(tmp):
        with open(f"{tmp}/{f}", encoding="utf-8-sig") as fh:
            header = fh.readline().strip()
        assert header == EXPECTED_HEADER, f"Unexpected header in {name}/{f}"
    os.rename(tmp, target)
    print("unzipped", name)

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, StringType

COLUMNS = ["date_received", "product", "sub_product", "issue", "sub_issue", "narrative",
           "company_public_response", "company", "state", "zip_code", "tags", "submitted_via",
           "date_sent_to_company", "company_response", "timely_response", "complaint_id"]
schema = StructType([StructField(c, StringType()) for c in COLUMNS])

stream = (spark.readStream.format("cloudFiles")
          .option("cloudFiles.format", "csv")
          .option("header", "true")
          .option("multiLine", "true")
          .option("escape", '"')
          .option("pathGlobFilter", "*.csv")
          .schema(schema)
          .load(CSV)
          .withColumn("_source_file", F.col("_metadata.file_path"))
          .withColumn("_ingested_at", F.current_timestamp()))

(stream.writeStream
       .option("checkpointLocation", CHECKPOINT)
       .trigger(availableNow=True)
       .toTable(BRONZE)
       .awaitTermination())

# COMMAND ----------

spark.sql(f"ALTER TABLE {BRONZE} SET TBLPROPERTIES ('delta.appendOnly' = 'true')")

bad = spark.sql(f"""
    SELECT _source_file FROM {BRONZE}
    GROUP BY _source_file HAVING count(*) <> count(DISTINCT complaint_id)
""").count()
assert bad == 0, f"{bad} files have split or duplicate rows"

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT substr(date_received, 1, 7) AS month,
# MAGIC        count(*) AS rows,
# MAGIC        count_if(product LIKE 'Credit card%') AS cc,
# MAGIC        count_if(product LIKE 'Credit card%' AND narrative <> '') AS cc_narr
# MAGIC FROM dev.complaints.bronze_complaints
# MAGIC GROUP BY 1 ORDER BY 1;