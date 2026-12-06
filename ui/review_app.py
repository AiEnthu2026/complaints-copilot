import streamlit as st
from langgraph.types import Command

from agent import checkpoint, tracing
from agent.graph import build

st.set_page_config(page_title="Complaint review", layout="wide")
st.title("Drafts awaiting review")
tracing.enable()


def pending(app, saver):
    threads = {t.config["configurable"]["thread_id"] for t in saver.list(None)}
    items = []
    for tid in sorted(threads):
        cfg = {"configurable": {"thread_id": tid}}
        found = [i for t in app.get_state(cfg).tasks for i in t.interrupts]
        if found:
            items.append((tid, found[0].value))
    return items


with checkpoint.saver() as saver:
    app = build(checkpointer=saver, human_review_enabled=True)
    items = pending(app, saver)
    if not items:
        st.info("Nothing awaiting review.")
    for tid, p in items:
        with st.expander(f"{p['complaint_id']} · {p['issue']}", expanded=True):
            st.caption(f"Confidence {p.get('confidence', 0):.2f} · cites {', '.join(p.get('cited_ids', [])) or 'none'}")
            st.markdown("**Reviewer note**")
            st.write(p["reviewer_note"])
            draft = st.text_area("Customer reply", p["draft"], key=f"d-{tid}", height=220)
            comment = st.text_input("Comment", key=f"c-{tid}")
            approve, edit, reject = st.columns(3)
            decision = None
            if approve.button("Approve", key=f"a-{tid}"):
                decision = {"action": "approve", "comment": comment}
            if edit.button("Save edit", key=f"e-{tid}"):
                decision = {"action": "edit", "draft": draft, "comment": comment}
            if reject.button("Reject", key=f"r-{tid}"):
                if comment:
                    decision = {"action": "reject", "comment": comment}
                else:
                    st.warning("Add a comment explaining the rejection.")
            if decision:
                app.invoke(Command(resume=decision), {"configurable": {"thread_id": tid}})
                st.rerun()