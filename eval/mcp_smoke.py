import sys

import anyio
from mcp import Client, StdioServerParameters


async def main():
    params = StdioServerParameters(command=sys.executable, args=["-m", "agent.mcp_server"])
    async with Client(params) as client:
        print("server:", client.server_info)
        tools = await client.list_tools()
        print("tools:", [t.name for t in tools.tools])
        res = await client.call_tool("search_cases", {"query": "late fee after autopay failed", "k": 2})
        print("error:", res.is_error)
        print(res.content[0].text[:400])


if __name__ == "__main__":
    anyio.run(main)