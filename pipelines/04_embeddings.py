# Databricks notebook source
# MAGIC %pip install openai --quiet

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

dbutils.widgets.text("endpoint", "https://aif-complaints-copilot-dev.services.ai.azure.com")
dbutils.widgets.text("deployment", "text-embedding-3-small")
dbutils.widgets.text("batch_size", "100")

# COMMAND ----------

# MAGIC %md
# MAGIC client and target table

# COMMAND ----------

import time
from datetime import datetime, timezone
from openai import AzureOpenAI

GOLD = "dev.complaints.gold_cc_complaints"
EMB = "dev.complaints.cc_embeddings"
DEPLOYMENT = dbutils.widgets.get("deployment")
BATCH = int(dbutils.widgets.get("batch_size"))
MAX_CHARS = 8000

client = AzureOpenAI(
    azure_endpoint=dbutils.widgets.get("endpoint"),
    api_key=dbutils.secrets.get("complaints", "foundry-api-key"),
    api_version="2024-10-21",
    max_retries=8,
)

spark.sql(f"""
CREATE TABLE IF NOT EXISTS {EMB} (
  complaint_id BIGINT, date_received DATE, issue STRING, company STRING,
  narrative STRING, embedding ARRAY<FLOAT>, model STRING, embedded_at TIMESTAMP
) TBLPROPERTIES (delta.enableChangeDataFeed = true)
""")

# COMMAND ----------

# MAGIC %md
# MAGIC what still needs embedding

# COMMAND ----------

spark.sql(f"DELETE FROM {EMB} WHERE complaint_id NOT IN (SELECT complaint_id FROM {GOLD})")

todo = (spark.table(GOLD)
        .join(spark.table(EMB).select("complaint_id"), "complaint_id", "left_anti")
        .select("complaint_id", "date_received", "issue", "company", "narrative")
        .collect())
print(len(todo), "to embed")

# COMMAND ----------

# MAGIC %md
# MAGIC embed in batches, write in chunks

# COMMAND ----------

schema = spark.table(EMB).schema
buffer, start = [], time.time()
for i in range(0, len(todo), BATCH):
    batch = todo[i:i + BATCH]
    resp = client.embeddings.create(model=DEPLOYMENT, input=[r.narrative[:MAX_CHARS] for r in batch])
    now = datetime.now(timezone.utc)
    for r, d in zip(batch, sorted(resp.data, key=lambda d: d.index)):
        buffer.append((r.complaint_id, r.date_received, r.issue, r.company, r.narrative,
                       d.embedding, DEPLOYMENT, now))
    if len(buffer) >= 2000 or i + BATCH >= len(todo):
        spark.createDataFrame(buffer, schema).write.mode("append").saveAsTable(EMB)
        print(f"{i + len(batch)}/{len(todo)} done, {time.time() - start:.0f}s")
        buffer = []

# COMMAND ----------

# MAGIC %md
# MAGIC gate

# COMMAND ----------

models = [row.model for row in spark.sql(f"SELECT DISTINCT model FROM {EMB}").collect()]
assert models == [DEPLOYMENT], f"Embeddings table mixes models: {models}"

r = spark.sql(f"""
    SELECT count(*) AS n, count(DISTINCT complaint_id) AS ids,
           min(size(embedding)) AS mn, max(size(embedding)) AS mx
    FROM {EMB}
""").first()
gold = spark.table(GOLD).count()
assert r.n == r.ids == gold and r.mn == r.mx == 1536, (r, gold)
print(r)