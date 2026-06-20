# Multi-Agent Orchestration (LangGraph) — Best Practices

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

<best-practice id="explicit-retry-counters">Use explicit retry counters in the state to prevent infinite loops.</best-practice>
<gotcha id="infinite_loop_risk">Infinite loops can occur if the critic_retries logic is not strictly enforced or if the prompt for the Critic doesn't provide clear enough criteria for approval.</gotcha>
