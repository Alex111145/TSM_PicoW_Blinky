# MCP design

Design of the «Get recommendation» flow after the lesson of 27 Oct 2026 (Protocols, MCP, Agentic AI). Ticket T20.

- [Corrected_Diagram_MCP.pdf](Corrected_Diagram_MCP.pdf): the backend runs the tool loop, the LLM only asks for tools. Steps 2 to 4 repeat until the LLM returns a final answer; nothing outside the private network can reach the MCP server.
- [Roles_MCP.pdf](Roles_MCP.pdf): what the LLM, the orchestrator, the MCP client and the MCP server do and do not do.

Implementation: T21 (MCP server), T22 (MCP client + orchestrator with the school LLM), T23 («Get temperature» + «Get recommendation» buttons), T24 (docker-compose), T26 (tests). The CI agent that chooses the tests after each commit is T25; critical assessment T27, design spec T28.

## Professor feedback (forwarded to the group on 16 Nov 2026)

Prof. Ingram's only remark on the first, hand-drawn version of the diagram was about the note "the MCP server needs to be publicly reachable": when the MCP client and the tool execution loop run in our own backend, the MCP server does not need to be publicly reachable.

The corrected diagram above and the design already follow this: the MCP server is a subprocess of the backend over stdio, with no port and no container of its own (`web/app/mcp_client.py`; `design/design_specification.md`, sections 2, 4 and 7). Only the backend talks to the MCP server, never the LLM. Since 18 Nov the PDFs show the school LLM (LiteLLM) outside the private network, reached over HTTPS (Ollama only offline); the roles are the same. The HTML sources of both PDFs are in `docs/mcp/src/` (print to PDF with Chrome, A4 landscape).
