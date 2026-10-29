# python -m mcp_server (from web/): MCP server over stdio, started by the backend. No port, so not reachable from outside.
from .server import mcp

mcp.run()
