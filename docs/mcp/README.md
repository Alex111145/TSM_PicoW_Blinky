# MCP design

Design of the «Get recommendation» flow after the lesson of 27 Oct 2026 (Protocols, MCP, Agentic AI). Ticket T20.

- [Corrected_Diagram_MCP.pdf](Corrected_Diagram_MCP.pdf): the backend runs the tool loop, the LLM only asks for tools. Steps 2 to 4 repeat until the LLM returns a final answer; nothing outside the private network can reach the MCP server.
- [Roles_MCP.pdf](Roles_MCP.pdf): what the LLM, the orchestrator, the MCP client and the MCP server do and do not do.

Implementation: T21 (MCP server), T22 (MCP client + orchestrator with the school LLM), T23 («Get temperature» + «Get recommendation» buttons), T24 (docker-compose), T26 (tests). The CI agent that chooses the tests after each commit is T25; critical assessment T27, design spec T28.
