# Asynchronous Event Bus

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

The `EventBus` is a singleton class designed to decouple agent logic from external side effects (like logging, UI updates via WebSockets, or notification systems). When an agent starts thinking or finishes a task, it "emits" an event. The bus identifies all registered listeners for that event and executes them as background tasks using `asyncio.create_task`. This ensures that the main execution thread of the agent isn't blocked by logging overhead or slow downstream consumers. By utilizing this pattern, the system remains responsive even when multiple external systems are consuming data from a single agent action.
