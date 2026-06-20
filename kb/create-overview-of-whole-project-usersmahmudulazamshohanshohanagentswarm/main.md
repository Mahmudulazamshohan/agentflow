---
title: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation
topic: create overview of whole project /Users/mahmudulazamshohan/Shohan/agentswarm/
generated_at: 2026-06-13T06:14:36.134416+00:00
model: gemma4:12b
swarm_version: 0.1.0
---

<!-- Machine-Readable Structured Metadata -->
<metadata>
{
  "@context": "https://schema.org",
  "@type": "TechArticle",
  "headline": "AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation",
  "subject": "create overview of whole project /Users/mahmudulazamshohan/Shohan/agentswarm/",
  "category": "AI Agent Orchestration",
  "keyConcepts": [
    "Stateful Graph Architecture",
    "Template Method Pattern",
    "Asynchronous Event Bus",
    "Stateful Pipeline Nodes"
  ],
  "dependencies": [
    "langgraph",
    "langchain",
    "loguru",
    "pydantic"
  ],
  "coreUtils": [
    "SwarmContext",
    "EventBus",
    "ToolLoop"
  ]
}
</metadata>

## Overview: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

The AgentSwarm project is a sophisticated multi-agent orchestration framework designed specifically for automated knowledge base generation. By leveraging LangGraph, the system moves beyond simple linear chains to implement a stateful graph architecture where agents (Researcher, Critic, Writer) operate as nodes in a directed graph. The core design philosophy centers on decoupling agent logic from infrastructure concerns through an asynchronous event bus and a standardized base class implementation. This ensures that while individual agents focus on specialized tasks—such as information retrieval or content synthesis—the underlying system handles state persistence, retry logic, and real-time telemetry.

The architecture is structured into three distinct layers: the Core Engine (handling LLM interactions via LangChain abstractions), the Orchestration Layer (managing complex workflows through LangGraph's state machine capabilities), and the Communication & Infrastructure layer (providing a pub/sub mechanism for internal events). This modularity allows for high scalability and complex feedback loops, such as a Critic agent rejecting a draft and triggering an automatic re-generation by the Writer. By isolating these concerns, AgentSwarm provides a robust foundation for building production-grade AI agents that can perform iterative refinement of content until specific quality thresholds are met.

## Key Concepts: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

The AgentSwarm architecture is built upon several foundational pillars that enable scalable multi-agent collaboration. At its core lies the **Stateful Graph Architecture**, where LangGraph manages the lifecycle of a task as a state machine. Unlike standard linear pipelines, this allows for non-linear transitions and recursive loops based on conditional logic (e.g., `route_after_critic`). 

The system utilizes a **Template Method Pattern** via the `Agent` base class to standardize how LLMs interact with tools and process "thinking" blocks. This ensures that regardless of whether an agent is performing research or critique, the underlying execution loop—handling streaming, tool-calling iterations, and context management—remains consistent. 

Furthermore, the **Asynchronous Event Bus** serves as a decoupled communication layer. By utilizing a singleton pattern, it allows for "fire-and-forget" events like `agent:thinking` or `agent_start`, which can be consumed by external systems (logging, UI updates) without blocking the primary execution thread of the agent.

<glossary>
- **SwarmState**: A shared data container (typically a TypedDict) that persists across nodes in the LangGraph, ensuring continuity of context like research notes and feedback scores.
- **Tool Loop**: The iterative process where an LLM decides to call a tool, processes the output, and determines its next action within a defined `MAX_TOOL_ITERATIONS` limit.
- **Thinking Block**: A specific handling mechanism for models (like DeepSeek) that provide reasoning content before their final response, often wrapped in `<think>` tags.
- **Stateful Pipeline Nodes**: Functional wrappers around agent logic that inject infrastructure concerns such as retry logic (`_run_with_retry`) and timeout management.
</glossary>

## Examples: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

### Multi-Agent Orchestration (LangGraph)
The system utilizes LangGraph to define the lifecycle of knowledge base generation as a state machine. Instead of a simple linear chain, it uses a graph where nodes represent agent actions and edges represent transitions based on logic or conditions.

```python
# Path: src/pipeline/nodes.py
# Purpose: Conditional routing based on Critic's evaluation
def route_after_critic(state: SwarmState, max_retries: int = 1) -> str:
    report = state.get("critic_report")
    retries = state.get("critic_retries", 0)
    if report and not report.approved and retries <= max_retries:
        logger.info("[pipeline] critic rejected (score={:.2f}), re-running writer", report.score)
        return "writer"
    return "__end__"
```

### Core Agent Framework
The `Agent` class serves as the foundational abstraction for all specialized agents. It uses the Template Method Pattern to ensure consistent behavior across different agent types.

```python
# Path: src/agents/base.py
# Purpose: Base class implementing the core execution loop for all agents
class Agent(abc.ABC):
    async def _run_with_tools(self, context: AgentContext) -> str:
        # Logic to handle tool-calling loops and streaming
        for iteration in range(self.MAX_TOOL_ITERATIONS):
            async for chunk in llm_with_tools.astream(messages):
                # Emit thinking events if reasoning content is present
                reasoning = chunk.additional_kwargs.get("reasoning_content", "")
                if reasoning:
                    bus.emit("agent:thinking", AgentThinkingEvent(...))
```

### Asynchronous Event Bus
The `EventBus` is a singleton class designed to decouple agent logic from external side effects like logging or UI updates.

```python
# Path: src/server/event_bus.py
# Purpose: Singleton for fire-and-forget event dispatching
class EventBus:
    def emit(self, event: str, data: Any = None) -> None:
        callbacks = self._listeners.get(event)
        if not callbacks: return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        for cb in callbacks:
            loop.create_task(self._safe_invoke(cb, event, data))
```

### Stateful Pipeline Nodes
Nodes are created using factory functions that wrap raw agent logic with infrastructure concerns like retry logic and timeouts.

```python
# Path: src/pipeline/nodes.py
# Purpose: Wrapping agent execution with retry and timeout logic
async def _run_with_retry(agent: Agent, ctx: AgentContext) -> Any:
    for attempt in range(_MAX_RETRIES + 1):
        try:
            result = await asyncio.wait_for(agent.run(ctx), timeout=_AGENT_TIMEOUT)
            return result
        except TimeoutError:
            raise TimeoutError(f"Agent '{agent.name}' timed out")
```

## Best Practices: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

The AgentSwarm system prioritizes reliability and scalability through several key engineering practices.

<best-practice id="explicit-retry-counters">Use explicit retry counters within the `SwarmState` to prevent infinite loops in complex graphs, especially when a Critic agent rejects a draft multiple times.</best-practice>
<best-practice id="specific-event-naming">Utilize highly specific event names (e.g., `agent:thinking`, `tool_call_started`) rather than generic labels to allow for granular filtering and targeted logic in the EventBus listeners.</best-practice>
<best-practice id="lean-context-passing">Maintain a lean `AgentContext` by only passing information strictly required for the current step, thereby preserving the LLM's context window for relevant task data.</best-practice>

<gotcha id="infinite_loop_risk">Infinite loops can occur if the `critic_retries` logic is not strictly enforced or if the Critic prompt lacks clear criteria for what constitutes a "pass."</gotcha>
<gotcha id="max_tool_iterations_limit">The default `MAX_TOOL_ITERATIONS` (10) may prematurely terminate an agent's execution if a complex task requires extensive sequential tool interactions.</gotcha>
<gotcha id="timeout_mismatch">Timeout values must be synchronized with the LLM provider's internal limits; if the local node timeout is shorter than the provider's response time, valid results will be cut off prematurely.</gotcha>

## References: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)
- [LangChain Tool Integration](https://python.langchain.com/docs/how_many_tools_can_i_use/)
- [Ollama API Documentation](https://github.com/ollama/ollama)
- [Python asyncio documentation](https://docs.python.org/3/library/asyncio.html)
- [Loguru Library](https://github.com/Delsean/loguru)

## Summary: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

AgentSwarm provides a robust, production-ready framework for multi-agent orchestration by combining LangGraph's stateful graph logic with a modular, event-driven architecture. Key design decisions include the use of the Template Method Pattern to ensure consistent agent behavior and an asynchronous Event Bus to decouple core logic from side effects. Critical trade-offs involve balancing timeout limits against LLM processing times and enforcing strict retry counters to prevent infinite loops in complex feedback cycles.
