import pandas as pd
import streamlit as st

from agent import monitoring

st.set_page_config(page_title="Agent monitoring", layout="wide")
st.title("Agent monitoring")

df = monitoring.load_runs()
if df.empty:
    st.info("No runs logged yet.")
    st.stop()

sources = st.multiselect("Source", sorted(df["source"].unique()), default=sorted(df["source"].unique()))
first, last = df["day"].min(), df["day"].max()
start, end = st.date_input("Dates", (first, last), min_value=first, max_value=last)
view = df[df["source"].isin(sources) & df["day"].between(start, end)]

s = monitoring.summarise(view)
for msg in monitoring.breaches(s):
    st.error(f"SLO breach: {msg}")
if s.get("runs") and not monitoring.breaches(s):
    st.success("All SLOs met")
if not s.get("runs"):
    st.stop()

cols = st.columns(5)
cols[0].metric("Runs", s["runs"])
cols[1].metric("Escalation rate", f"{s['escalation_rate']:.0%}")
cols[2].metric("Latency p50 / p95", f"{s['latency_p50_s']}s / {s['latency_p95_s']}s")
cols[3].metric("Tokens p50 / p95", f"{s['tokens_p50']} / {s['tokens_p95']}")
cols[4].metric("Refusal rate", f"{s['refusal_rate']:.0%}")

left, right = st.columns(2)
with left:
    st.subheader("Escalation triggers")
    st.bar_chart(pd.Series(s["triggers"]))
with right:
    st.subheader("Reviewer outcomes")
    if s["reviewed"]:
        st.bar_chart(view["review"].dropna().value_counts())
        st.caption(f"{s['reviewed']} reviewed · median wait {s['review_wait_p50_s']:.0f}s")
    else:
        st.write("No reviewed drafts in this view.")

st.subheader("By day")
daily = view.groupby("day").agg(runs=("decision", "size"),
                                escalation_rate=("decision", lambda d: (d == "escalate").mean()))
daily.index = daily.index.astype(str)
a, b = st.columns(2)
a.bar_chart(daily["runs"])
b.line_chart(daily["escalation_rate"])

st.subheader("Recent escalations")
recent = view[view["decision"] == "escalate"].sort_values("logged_at", ascending=False)
st.dataframe(recent[["logged_at", "complaint_id", "issue", "reason", "source"]].head(20), hide_index=True)