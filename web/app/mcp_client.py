import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .config import WEB_DIR


class McpTools:
    """MCP client of the backend: starts the MCP server (python -m mcp_server) as a subprocess over stdio,
    reads the tool list once and runs the tools the LLM asks for. The server has no port."""

    def __init__(self, settings):
        self.params = StdioServerParameters(command=sys.executable, args=["-m", "mcp_server"], cwd=str(WEB_DIR),
                                            env={**os.environ, "STATE_FILE": str(settings.state_file)})
        self.session = None
        self.tools = []

    async def start(self, stack):
        """Connects inside an AsyncExitStack, which closes the session and stops the server on shutdown."""
        read, write = await stack.enter_async_context(stdio_client(self.params))
        self.session = await stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        self.tools = (await self.session.list_tools()).tools
        print("MCP tools:", ", ".join(t.name for t in self.tools))

    def definitions(self):
        """Tool list in the OpenAI format (tools=[...]) for the LLM."""
        return [{"type": "function", "function": {"name": t.name, "description": t.description or "",
                                                  "parameters": t.inputSchema}} for t in self.tools]

    async def call(self, name, arguments):
        """tools/call; returns the result as text (errors too, so the LLM can correct its call)."""
        result = await self.session.call_tool(name, arguments)
        text = "\n".join(c.text for c in result.content if getattr(c, "text", None))
        return f"error: {text}" if result.isError else text
