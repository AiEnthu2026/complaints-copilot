from functools import lru_cache

import mlflow
from databricks.ai_search.client import AISearchClient
from openai import AzureOpenAI

from agent import config
from agent.llm import auth_kwargs

COLUMNS = ["complaint_id", "issue", "company", "narrative"]


@lru_cache
def _openai() -> AzureOpenAI:
    return AzureOpenAI(azure_endpoint=config.AOAI_ENDPOINT, api_version=config.AOAI_VERSION,
                       **auth_kwargs(), max_retries=3)


@lru_cache
def _index():
    client = AISearchClient(workspace_url=f"https://{config.DBX_HOST}",
                            personal_access_token=config.DBX_TOKEN, disable_notice=True)
    return client.get_index(config.VS_ENDPOINT, config.VS_INDEX)


def embed(text: str) -> list[float]:
    resp = _openai().embeddings.create(model=config.EMBED_DEPLOYMENT, input=[text[:8000]])
    return resp.data[0].embedding


@mlflow.trace(span_type="RETRIEVER")
def search(text: str, k: int = 5, exclude_id: int | None = None) -> list[dict]:
    res = _index().similarity_search(query_vector=embed(text), columns=COLUMNS, num_results=k + 1)
    cols = [c["name"] for c in res["manifest"]["columns"]]
    rows = [dict(zip(cols, r)) for r in res["result"]["data_array"]]
    hits = [r for r in rows if int(r["complaint_id"]) != exclude_id][:k]
    return [{"complaint_id": str(int(r["complaint_id"])), "product": "Credit card",
             "issue": r["issue"], "score": float(r["score"]),
             "company": r["company"], "snippet": r["narrative"][:600]} for r in hits]