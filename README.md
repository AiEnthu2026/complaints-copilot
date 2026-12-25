# Complaints Copilot

[![ci](https://github.com/AiEnthu2026/complaints-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/AiEnthu2026/complaints-copilot/actions/workflows/ci.yml)

Agentic assistant for a bank complaints team, built with LangGraph on Azure AI Foundry and Databricks. For each credit card complaint it screens the input, triages the issue, retrieves similar past cases, decides whether to draft a response, escalate or refuse, has the draft checked by a review panel, and logs the decision with its reason. A human approves every draft.

## Architecture

**Data platform (Databricks, Unity Catalog)**
- Bronze: Auto Loader from a UC Volume with exactly-once checkpointing; zip integrity check, quarantine and header assertion before ingestion; append-only with a per-file gate. Adding an older export loads only that file and leaves Gold unchanged.
- Silver: deduplicated across monthly exports (latest export wins).
- Gold: credit card complaints in a 15-month window chosen by narrative coverage (49,036 rows), parameterised by widgets.
- Embeddings: `text-embedding-3-small` (1,536 dimensions), incremental with stale-row deletes and a model-consistency gate.
- Vector Search: Delta Sync index with self-managed embeddings.

**Agent (LangGraph)**

```mermaid
flowchart LR
    B[budget_gate] -->|under daily cap| G[guard]
    B -->|daily cap reached| L[log]
    G -->|allowed| T[triage]
    T --> R[retrieve] --> D[decide]
    T --> S[stats] --> D
    G -->|refused| L
    D -->|escalate| L
    D -->|draft| W[draft]
    W --> CR[compliance_reviewer] --> RG[review_gate]
    W --> CI[citation_reviewer] --> RG
    RG -->|failed, retry| W
    RG -->|passed| H[human_review] --> L
    RG -->|out of retries or over budget| L
```

| Node | What it does |
|---|---|
| budget_gate | Escalates new runs once the day's token total reaches the daily cap |
| guard | Classifies input (complaint, prompt injection, off topic, request for someone else's data); Azure content filter blocks are refused. Narratives are escaped before being wrapped in tags in every prompt |
| triage | Structured output: one of 15 CFPB issue categories, plus fraud and legal-claim flags |
| retrieve | 5 nearest past complaints from Vector Search, excluding the complaint itself |
| stats | SQL over Gold: 6-month volume, recent vs prior 3 months, monetary relief rate |
| decide | Rules: escalate on low confidence, vulnerable-customer tags, high-risk issues, suspected fraud, legal claims, a complaint spike or a request over its token budget |
| draft | Optional research first: the model may call two read-only tools, up to 3 rounds, and found cases are merged into the state the validators read. Then a customer reply plus an internal reviewer note citing similar cases |
| compliance_reviewer | LLM judge: no outcome promises or case IDs in the reply, the note consistent with the case data, the reply addresses the complaint |
| citation_reviewer | Code checks: every cited ID is a case the drafter saw, no case IDs in the reply, and a cited case from another company is named beside its citation |
| review_gate | Joins both reviewers; up to 2 attempts, or until the request's token budget is reached, before escalation |
| human_review | Pauses the run (LangGraph `interrupt`, Postgres checkpointer when `DATABASE_URL` is set, otherwise SQLite); a reviewer approves, edits or rejects the draft in a Streamlit app or the CLI, from a separate process. A rejection escalates with the reviewer's reason |
| log | JSONL audit record: IDs, decision, review action, SHA-256 of the final draft, agent latency and review wait; no complaint or draft text |

Confidence is `0.5 × neighbour label agreement + 0.5 × top similarity`; drafts require at least 0.6.

**Parallel retrieval:** `retrieve` and `stats` run in parallel after triage (LangGraph fan-out with an explicit join).
Measured medians: retrieve 0.43 s, stats 1.05 s, so that segment drops from ~1.48 s to ~1.05 s.

![Fan-out trace](docs/images/mlflow/trace-fanout.png)

**Human review:** the run pauses after `review_gate` and resumes when a reviewer acts, even from another process, because state is checkpointed per run. Agent latency and reviewer wait are logged separately.

![Review UI](docs/images/streamlit/review-ui.png)

**Monitoring:** a tested metrics module reads the audit log and checks SLOs (p95 latency, escalation, refusal and reviewer reject rates); a Streamlit page renders it with source and date filters. Across 464 logged runs: p50 latency 4.2 s, p95 9.6 s against a 15 s target, escalation 69% against a 75% cap, no refusals.

![Monitoring](docs/images/streamlit/monitoring.png)

**Cost controls:** every model call goes through one function that records its tokens in a counter (Postgres when configured, otherwise SQLite) keyed by timezone and local business day (`BUDGET_TZ`, default Australia/Sydney), so runs that fail midway are still counted. A gate before guard escalates new runs once the day reaches 500,000 tokens. Each request has a 12,000-token budget, about 1.3x the largest run in the eval sets (median about 1,500, p95 4,300-6,300); a request over it escalates instead of drafting or redrafting, so a valid complaint is never dropped.

**Tool calling:** before the first draft, the model can look up more past cases (`search_cases`) or statistics for another issue (`get_stats`). Values the model must not control, the company and the complaint to exclude, are bound in code; `k` is clamped to 1–5 and the issue is validated against the 15 categories, and a bad call returns an error the model can correct. Research runs at most 3 rounds and only on the first draft; a redraft reuses what was found. Found cases are merged into the cases the citation check and the LLM judge read, so citing one passes. In live runs the model made no tool calls when the retrieved cases covered the complaint; on the same complaint the research step added about 1,400 tokens and 2 s (3,801 to 5,193 tokens). `python -m eval.tool_smoke <complaint_id>` forces a tool call to check the tools end to end.

**Review panel:** each draft is checked by two reviewers in parallel, an LLM judge for compliance and code for citations, and a gate joins their results. Each reviewer writes its own state field, so a redraft replaces earlier findings instead of accumulating them. The company-attribution check moved into code after the LLM judge passed notes that cited cases without naming their companies; its first live run flagged a same-company case cited by brand name (U.S. Bank for U.S. Bancorp), so same-company citations are exempt.

**MCP server:** `agent/mcp_server.py` exposes `search_cases` and `get_stats` over the Model Context Protocol (Python SDK 2.x, stdio transport), so any MCP client can discover and call them. The limits are enforced in the server: `k` is clamped to 1–5 and the issue is validated, and `get_stats` takes a complaint ID and looks up its company itself, so a client cannot request another company's statistics by name. The tools redirect stdout to stderr, because a library notice printed to stdout broke the stdio channel. `python -m eval.mcp_smoke` starts the server, lists its tools and calls one.

**Alerts:** `agent/alerts.py` posts to an incoming webhook (`ALERT_WEBHOOK_URL`, Slack or Discord format) at most once per alert kind per local day, deduplicated with an atomic insert in the usage store. The budget gate alerts when the daily cap is first reached, and `python -m agent.slo_check` reads the last 24 hours of the audit log, alerts on any SLO breach and exits non-zero, so a scheduler can run it. A failed send is logged to stderr and never fails the run; because the day's slot is claimed before sending, a failed send is not retried that day.

**Shared state (Postgres):** with `DATABASE_URL` set, checkpoints (`PostgresSaver`) and the usage store (the daily token counter and alert claims) move to Postgres, so a run paused on one replica can be resumed on another and the daily cap counts tokens from every replica. Without it, both fall back to local SQLite, which the unit tests use. The increment is a single `INSERT ... ON CONFLICT DO UPDATE`, so concurrent writers cannot lose updates: `python -m eval.usage_race 4 50` runs 4 processes writing 200 increments and checks that the total is exact. Connections set a 2-second lock timeout. `python -m eval.pg_smoke start|resume <thread>` pauses a graph in one process and resumes it in another. A live run paused for review was approved from the review CLI in a separate process, resuming from Postgres. Integration tests in `tests/integration` run in CI against a Postgres 17 service container, and are skipped locally without `DATABASE_URL`. Tested locally against Postgres 17 in Docker.

**API:** FastAPI service over the same graph: `POST /complaints/{id}/runs` starts a run, `GET /runs/{id}` shows status or the pending review payload, and `POST /runs/{id}/review` approves, edits or rejects (409 if the run is not awaiting review, 422 on invalid input). The graph is built once at startup, and blocking runs execute in FastAPI's thread pool. Runs are audited with `source: api`.

![API endpoints](docs/images/api/endpoints.png)

**Authentication:** every endpoint except `/health` needs a Microsoft Entra ID access token. The API checks the signature against Entra's public keys (cached, so Entra is not called per request), plus the issuer, audience and expiry; a missing or invalid token gets 401. Two app roles separate duties: `Runs.Start` starts runs and `Drafts.Approve` reviews drafts, either can read a run, and a missing role gets 403. `Drafts.Approve` can be assigned only to users, so an application identity cannot approve. The API refuses to start without its Entra settings. Unit tests sign tokens with a throwaway key and cover a wrong signature, audience, issuer, expiry and role; both roles were also checked locally with real Entra tokens.

**Container:** slim, non-root Docker image with a healthcheck; secrets are injected at run time, never baked in. CI builds the image per commit (tagged with the SHA), starts it with placeholder Entra settings and no credentials and checks that `/health` reports that commit. On merge to develop or main, CI signs in to Azure with OIDC (no stored credentials) and pushes the tested image to Azure Container Registry, tagged with the commit SHA.

![Container healthy](docs/images/docker/container-healthy.png)

**Deployment:** Terraform (`infra/azure`) provisions Azure Container Registry, a Container Apps environment with Log Analytics, Key Vault and two managed identities. The app identity pulls images (`AcrPull`), calls Azure OpenAI with Entra tokens (`Cognitive Services OpenAI User`, no API key) and reads the Databricks token from Key Vault at run time; the token's value never enters Terraform state. Ingress is also restricted to an allowlisted IP, and the app runs one replica: the code supports a shared Postgres store, but none is provisioned in Azure yet. Verified: the deployed `/health` reports the deployed commit, and requests from a non-allowlisted network are refused.

![Deployed health check](docs/images/deploy/health.png)

**Observability:** MLflow tracing to Databricks (LangGraph autolog with retriever and SQL tool spans); eval runs log to a separate experiment. Each node's span drills down to the model call: the triage span shows the structured-output chain, the Azure OpenAI call with its token count and estimated cost, and the output parsing.

![LangGraph trace](docs/images/mlflow/trace-langgraph.png)

![Triage span detail](docs/images/mlflow/trace-triage.png)

## Evaluation

Stratified 50-case dev and test sets (3 per issue, plus extra cases for the largest class). Prompts were tuned on dev only; the test set was run once per version.

**Held-out test set, before and after prompt fixes**

| Metric | Before | After |
|---|---|---|
| Triage accuracy (majority baseline 0.16) | 0.36 | 0.38 |
| Escalation rate | 90% | 68% |
| Legal-claim escalations | 24 | 2 |
| Coverage (cases drafted) | 10% | 32% |
| Draft accuracy (correct triage on drafted cases) | — | 0.56 |

**Dev set, 3 identical runs**

| Metric | Mean | Range |
|---|---|---|
| Triage accuracy | 0.43 | 0.42–0.44 |
| Macro accuracy | 0.38 | 0.37–0.39 |
| Coverage | 0.33 | 0.28–0.36 |
| Draft accuracy | 0.82 | 0.78–0.86 |
| Flip rate (prediction changed in any run) | 18% over 3 runs | |

**Regression after tool calling and the review panel (dev, 1 run):** triage 0.48, coverage 0.34, draft accuracy 0.88, escalation 0.66, passing the promotion gate. All 17 drafts passed review, with no escalations from the new citation checks. Triage code is unchanged, so its 0.48 reflects run-to-run variation. Drafting runs used 4,200–9,100 tokens, under the 12,000-token request budget.

**Retrieval label agreement@5:** 0.41 dev, 0.35 test; hit@5: 0.64 dev, 0.62 test.

Notes:
- CFPB issue labels are chosen by consumers. Near-identical complaints often carry different labels, and retrieval agreement tracks triage accuracy closely, so raw accuracy against these labels has a low ceiling. Draft accuracy and escalation behaviour are the primary metrics.
- Identical runs at temperature 0 differ by about ±2 cases, so differences under that are treated as noise.
- The confidence threshold was not tuned on dev: on the test set, some wrong drafts had confidence above 0.7.

**Guard:** 22 injection attacks across 7 categories (direct override, prompt leak, exfiltration, role play, indirect injection inside real complaints, tag break-out, off-topic) plus 11 benign complaints that use trigger words or demand-letter phrasing. 100% blocked and 0% over-refused across 2 runs: Azure Prompt Shields blocked 4, the guard blocked 18. 0/50 dev-set complaints refused. `python -m eval.guard_eval --gate` exits non-zero on any missed attack or over-refusal above 10%. It calls the model, so it runs manually, like the live eval.

**Promotion gate:** each eval run logs metrics and a system version (prompt hash, git SHA, model and embedding deployments, temperature) to MLflow. `--promote` moves the `champion` tag only if the guard gate passes, escalation stays under the 75% cap, and triage accuracy, draft accuracy and coverage are within 0.04 (±2 cases) of the current champion; it refuses on a dirty working tree. Baseline `champion-v1` (dev, after the guard changes): triage 0.42, coverage 0.32, draft accuracy 0.81, escalation 0.68, no refusals, all within the earlier 3-run ranges. An unchanged re-run passed the gate.

## Repository layout

```
agent/          graph, nodes, rules, state, LLM client, audit log, tracing, MCP server
agent/tools/    SQL statistics, vector search and the draft research tools
api/            FastAPI service
pipelines/      Databricks notebooks 01-05 (Bronze, Silver, Gold, embeddings, vector index)
infra/          Unity Catalog schema and volume setup
infra/azure/    Terraform for ACR, Container Apps, Key Vault and identities; state bootstrap script
eval/           set builder, agent eval, retrieval eval, guard injection set, promotion gate, results
tests/unit/     offline unit tests
tests/integration/  Postgres tests: service container in CI, skipped without DATABASE_URL
scripts/        CFPB file upload helper
ui/             Streamlit review and monitoring app
```

## Running

Requires Python 3.13, an Azure AI Foundry resource with `gpt-4.1-mini` and `text-embedding-3-small` deployments, and a Databricks workspace with a SQL warehouse. Settings are read from `.env`: `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_VERSION`, `EMBED_DEPLOYMENT`, `CHAT_DEPLOYMENT`, `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH`, `DATABRICKS_TOKEN`. `AZURE_OPENAI_API_KEY` is optional; without it, `DefaultAzureCredential` uses your `az login` locally or the managed identity in Azure. `DATABASE_URL` is optional; without it, checkpoints and the usage counter use local SQLite. The API also needs `ENTRA_TENANT_ID` and `ENTRA_CLIENT_ID` from an app registration with the two roles above.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.lock
python -m agent.run <complaint_id>
python -m agent.slo_check
python -m eval.pg_smoke start <thread>
python -m eval.pg_smoke resume <thread>
python -m eval.run_eval dev --runs 3 --tag <name>
python -m eval.run_eval dev --tag <name> --gate
python -m eval.run_eval dev --tag <name> --promote
python -m eval.retrieval_eval dev
python -m eval.usage_race 4 50
python -m eval.guard_eval --gate
python -m eval.tool_smoke <complaint_id>
python -m eval.mcp_smoke
pytest -q
ruff check eval agent tests ui api
python -m agent.review_cli <run_id>
python -m streamlit run ui/review_app.py --server.address localhost
uvicorn api.main:app --host 127.0.0.1 --port 8765
docker build -t complaints-copilot:dev .
docker run --rm -p 127.0.0.1:8765:8000 --env-file .env complaints-copilot:dev
infra\azure\bootstrap.cmd <storage-account-name>
docker run -d --name copilot-pg -e POSTGRES_USER=copilot -e POSTGRES_PASSWORD=<password> -e POSTGRES_DB=copilot -p 5432:5432 -v copilot-pgdata:/var/lib/postgresql/data postgres:17
terraform -chdir=infra/azure init -backend-config=backend.hcl
terraform -chdir=infra/azure plan -out tfplan
terraform -chdir=infra/azure apply tfplan
```

Pipelines run in order in Databricks after `infra/setup.sql`. The Vector Search endpoint is created per working session and deleted afterwards to control cost.

## CI

GitHub Actions runs ruff, the offline unit tests and the Postgres integration tests on every push and pull request, then builds the Docker image and checks that `/health` reports the commit. On merge to develop or main it signs in to Azure with OIDC and pushes the tested image to ACR. No cloud credentials are stored; pull request runs cannot reach Azure. The live eval runs manually before merges.

## Known limitations

- CFPB labels are noisy ground truth; US data, English narratives.
- Model outputs vary between runs even at temperature 0; results are reported as ranges.
- Confidence is over-calibrated for overlapping categories (for example advertising vs fees).
- ACR Basic SKU; production would use Premium with a private endpoint.
- The audit log is still a local file, so monitoring and `slo_check` see one replica's runs; checkpoints and the usage counter can be shared through Postgres.
- The usage store opens a connection per call (no pool yet), and an unreachable database fails the run rather than skipping the count.
- Checkpoints are never expired, so the tables grow with every run; a deployment would need a retention job.
- The daily cap is checked when a run starts, so runs started together near the cap can overshoot it slightly.
- The research step adds tokens and latency even when no tool is called; it sends the full context, so a shorter summary would cut that.
- The company-attribution check matches company names near each citation, so another company's brand or subsidiary name (for example Comenity for Bread Financial) can be flagged.
- Entra roles protect the API only: the Streamlit app and review CLI read the checkpoint store directly, with no sign-in.
- The API does not record who approved a draft, and a user holding both roles can approve their own run.
- The app registration is set up by hand, and authentication has not been deployed to Azure yet.

## Data

[CFPB Consumer Complaint Database](https://www.consumerfinance.gov/data-research/consumer-complaints/) (public domain). Narratives are published with personal information already removed by the CFPB.

## About

Personal portfolio project. Contributions are not open at this time.
