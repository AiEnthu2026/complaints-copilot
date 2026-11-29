# Complaints Copilot

Agentic assistant for a bank complaints team, built with LangGraph. For each complaint it screens the input, triages product and issue, retrieves similar past cases, decides whether to draft a response, escalate or refuse, checks its own draft, and logs the decision with its reason. A human approves every draft.

Data: CFPB Consumer Complaint Database (public domain).

## Status

Walking skeleton: typed state and graph wiring with stub nodes.

## Graph

```
guard -> triage -> retrieve -> stats -> decide -> draft -> self_check -> log
  |                                       |                  |
  +-- refuse --> log                      +-- escalate --> log
                                                             +-- redraft (bounded)
```

## Layout

```
agent/state.py   graph state
agent/graph.py   nodes, routing, graph build
agent/run.py     CLI entry point
tests/unit       unit tests
```

## Run

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m agent.run
```

## Data Notes

- Adding an older export (file 11) loaded only that file; Gold unchanged.