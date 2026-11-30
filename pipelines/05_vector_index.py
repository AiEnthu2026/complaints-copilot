# Databricks notebook source
# MAGIC %pip install databricks-ai-search --quiet

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

# MAGIC %md
# MAGIC create the endpoint (if missing)

# COMMAND ----------

from databricks.ai_search.client import AISearchClient

ENDPOINT = "vs-complaints"
SOURCE = "dev.complaints.cc_embeddings"
INDEX = "dev.complaints.cc_embeddings_index"

vsc = AISearchClient(disable_notice=True)
if not vsc.endpoint_exists(ENDPOINT):
    vsc.create_endpoint(name=ENDPOINT, endpoint_type="STANDARD")
vsc.wait_for_endpoint(ENDPOINT)
print(vsc.get_endpoint(ENDPOINT)["endpoint_status"]["state"])

# COMMAND ----------

# MAGIC %md
# MAGIC create the Delta Sync index on your own embeddings

# COMMAND ----------

if not vsc.index_exists(ENDPOINT, INDEX):
    vsc.create_delta_sync_index_and_wait(
        endpoint_name=ENDPOINT,
        source_table_name=SOURCE,
        index_name=INDEX,
        pipeline_type="TRIGGERED",
        primary_key="complaint_id",
        embedding_dimension=1536,
        embedding_vector_column="embedding",
    )
index = vsc.get_index(ENDPOINT, INDEX)
index.sync()
print(index.describe()["status"])

# COMMAND ----------

# MAGIC %md
# MAGIC sanity test, no Foundry call needed. Search with a stored vector; its own complaint should come back first, with a score near 1

# COMMAND ----------

row = spark.table(SOURCE).select("complaint_id", "issue", "embedding").first()
res = index.similarity_search(
    query_vector=row.embedding,
    columns=["complaint_id", "issue", "company"],
    num_results=5,
)
print("query:", row.complaint_id, row.issue)
for r in res["result"]["data_array"]:
    print(r)

top = res["result"]["data_array"][0]
assert int(top[0]) == row.complaint_id and top[-1] > 0.99, top
print("self-search ok:", top)

# COMMAND ----------

# MAGIC %md
# MAGIC Teardown(manual)

# COMMAND ----------

# vsc.delete_index(ENDPOINT, INDEX)
# vsc.delete_endpoint(ENDPOINT)