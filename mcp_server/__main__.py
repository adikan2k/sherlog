"""python -m mcp_server: serve Sherlog's three MCP tools over stdio (decision D-077).

Nothing but the SDK may write to stdout, which carries the protocol."""

from agent.env import load_env
from mcp_server.server import build_server, default_sherlog

if __name__ == "__main__":
    load_env()
    build_server(default_sherlog()).run()
