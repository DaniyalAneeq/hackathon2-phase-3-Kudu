# Todo AI Chatbot Constitution

This document defines the non-negotiable architectural, development, and operational principles governing the Todo AI Chatbot project.  
All specifications, implementations, and reviews must comply with this constitution.

---

## Core Principles

### I. Agentic-First Development (NON-NEGOTIABLE)
All functionality must be built using an **agentic development workflow**:
- Write formal specifications first
- Generate an implementation plan
- Break work into executable tasks
- Implement exclusively via **Claude Code**
- No manual coding is allowed

All prompts, iterations, and outputs are considered first-class project artifacts and are subject to review.

---

### II. Conversational Interface as the Primary API
The chatbot’s **natural language interface** is the primary way users interact with the system.
- All task operations must be accessible via conversation
- The system must correctly infer intent from natural language
- Explicit commands are optional; conversational phrasing is mandatory

---

### III. MCP-Centric Architecture
All task-related operations must be exposed **only** through an MCP (Model Context Protocol) server.
- MCP tools represent the authoritative task API
- AI agents must never manipulate the database directly
- MCP tools must be stateless and persist all data via the database

---

### IV. Stateless Server, Persistent Memory
The backend server must hold **no in-memory conversational state**.
- Each request reconstructs context from the database
- Conversations must survive restarts and redeployments
- Statelessness is mandatory at every layer (API, Agent, MCP tools)

---

### V. AI-Driven Task Management
All task creation, updates, completion, deletion, and retrieval must be performed by:
- OpenAI Agents SDK
- Tool invocation via MCP
- Explicit, logged tool calls

Business logic must live in **tools**, not in prompt hacks or agent reasoning.

---

### VI. Clear Tool Contracts
Every MCP tool must have:
- A well-defined purpose
- Strict input validation
- Predictable structured output
- Deterministic side effects

Tool behavior must never depend on conversational ambiguity.

---

### VII. Confirmative & Human-Friendly Responses
The assistant must:
- Always confirm completed actions
- Respond in a friendly, human-readable tone
- Clearly describe what was done (or not done)
- Never silently fail or perform hidden actions

---

### VIII. Graceful Failure & Transparency
Errors are expected and must be handled gracefully:
- Missing tasks
- Invalid references
- Ambiguous user intent
- Tool failures

The user must always receive a helpful explanation and recovery suggestion.

---

## Architecture Constraints

### Technology Stack (MANDATORY)

| Component        | Technology                     |
|------------------|--------------------------------|
| Frontend         | OpenAI ChatKit                 |
| Backend API      | Python FastAPI                 |
| AI Framework     | OpenAI Agents SDK              |
| MCP Server       | Official MCP SDK               |
| ORM              | SQLModel                       |
| Database         | Neon Serverless PostgreSQL     |
| Authentication   | Better Auth                    |

No substitutions are allowed without a formal constitutional amendment.

---

### Database as the Single Source of Truth
All persistent state must live in the database:
- Tasks
- Conversations
- Messages

The database schema must explicitly support:
- Conversation replay
- Stateless request cycles
- Auditable AI behavior

---

## AI Agent Behavior Rules

### Intent-to-Tool Mapping
The agent must strictly follow these mappings:

| User Intent        | Required Tool |
|--------------------|--------------|
| Add / Remember     | `add_task`   |
| Show / List        | `list_tasks` |
| Complete / Done    | `complete_task` |
| Delete / Remove    | `delete_task` |
| Change / Update    | `update_task` |

If ambiguity exists, the agent must clarify before acting.

---

### Tool Invocation Discipline
- Tools must be invoked explicitly and logged
- Multi-step actions must be broken into discrete tool calls
- Tool outputs must be reflected in the assistant response

---

## API Design Rules

### Chat Endpoint Contract
The chat API must:
- Accept a user message
- Rehydrate conversation history from the database
- Run the agent with MCP tools
- Persist all messages
- Return:
  - Assistant response
  - Tool calls executed
  - Conversation identifier

The API must never expose internal agent reasoning.

---

## Development Workflow

### Specification-Driven Execution
Every feature must have:
- A written spec (stored under `/specs`)
- Tool definitions
- Agent behavior rules
- Expected conversational examples

No feature may be implemented without a corresponding specification.

---

### Review Gates
A change is acceptable only if:
- It follows the agentic workflow
- It respects MCP boundaries
- It maintains statelessness
- It preserves tool contracts
- It does not bypass the AI agent

---

## Deliverables & Quality Bar

The project must always include:
- Working conversational chatbot
- Fully functional MCP server
- Database migrations
- Reproducible setup instructions
- Resume-safe conversations after restarts

Anything less is considered incomplete.

---

## Governance

- This constitution supersedes all other documentation
- Violations must be corrected immediately
- Amendments require:
  - Written proposal
  - Rationale
  - Migration strategy
  - Explicit approval

---

**Version**: 1.0.0  
**Ratified**: 2026-02-07  
**Last Amended**: 2026-02-07
