# Core Agent Framework — Best Practices

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

<best-practice id="lean-context">Keep the AgentContext lean to avoid polluting the LLM's context window.</best-practice>
<gotcha id="max_tool_iterations_limit">The MAX_TOOL_ITERATIONS limit can stop an agent prematurely if a complex task requires many sequential tool calls.</gotcha>
