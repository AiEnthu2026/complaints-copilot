import sys

from langchain_core.messages import HumanMessage, SystemMessage

from agent import llm, tracing
from agent.nodes import RESEARCH_PROMPT, _run_tool
from agent.tools import draft_tools, sql


def main():
    tracing.enable()
    cid = sys.argv[1]
    complaint = sql.get_complaint(int(cid))
    tools = draft_tools.make_tools(cid, complaint["company"])
    by_name = {t.name: t for t in tools}
    messages = [SystemMessage(RESEARCH_PROMPT), HumanMessage(complaint["narrative"])]
    msg, tokens = llm.call_with_tools(messages, tools, tool_choice="required")
    for call in msg.tool_calls:
        result = _run_tool(call, by_name)
        print(call["name"], call["args"], "->", str(result)[:300])
    print("tokens:", tokens)


if __name__ == "__main__":
    main()