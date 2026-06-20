# Stateful Pipeline Nodes — Best Practices

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

<best-practice id="factory_pattern">Use the _make_..._node factory pattern to keep core logic separated from orchestration.</best-practice>
<gotcha id="timeout_mismatch">Timeout values must be balanced; if the LLM's internal timeout is longer than the node's, it will cut off valid responses.</gotcha>
