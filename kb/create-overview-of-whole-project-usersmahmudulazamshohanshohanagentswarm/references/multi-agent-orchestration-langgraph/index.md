# Multi-Agent Orchestration (LangGraph)

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

The system utilizes LangGraph to define the lifecycle of knowledge base generation as a state machine. Instead of a simple linear chain, it uses a graph where nodes represent agent actions and edges represent transitions based on logic or conditions. For example, the `route_after_critic` function implements conditional logic: if a "Critic" agent rejects a draft (score < 0.75), the workflow loops back to the "Writer" node for revisions. This allows for iterative refinement of content until specific quality thresholds are met. The state is managed via a shared `SwarmState` object that persists across nodes, ensuring each agent has access to relevant historical data (e.g., research notes or previous feedback). By utilizing LangGraph, the system can handle complex branching and cycles that are difficult to manage in standard linear chains.
