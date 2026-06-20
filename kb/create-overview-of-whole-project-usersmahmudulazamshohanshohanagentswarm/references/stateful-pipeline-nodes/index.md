# Stateful Pipeline Nodes

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

Nodes in the pipeline are created using factory functions (e.g., `_make_researcher_node`). These functions wrap the raw agent logic with infrastructure concerns like retry logic, timeouts, and state mapping. For instance, the `_run_with_retry` decorator ensures that if an LLM provider returns a transient error, the system waits before retrying. It also enforces a strict 20-minute timeout (`_AGENT_TIMEOUT`) to prevent "zombie" processes from hanging the server. This layer acts as a protective wrapper, ensuring that individual agent failures do not crash the entire pipeline and that resources are reclaimed promptly.
