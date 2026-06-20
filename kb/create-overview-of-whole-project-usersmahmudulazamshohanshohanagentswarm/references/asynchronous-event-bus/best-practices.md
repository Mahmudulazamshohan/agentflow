# Asynchronous Event Bus — Best Practices

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

<best-practice id="specific-naming">Use specific event names (e.g., agent:thinking) rather than generic ones.</best-practice>
<gotcha id="fire_and_forget_errors">Errors in a listener do not bubble up to the agent logic; they are caught and logged internally by _safe_invoke.</gotcha>
