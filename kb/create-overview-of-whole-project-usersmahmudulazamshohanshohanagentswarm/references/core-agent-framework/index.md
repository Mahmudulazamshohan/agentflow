# Core Agent Framework

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

The `Agent` class (located in `src/agents/base.py`) serves as the foundational abstraction for all specialized agents. It uses the Template Method Pattern, where the high-level logic of running an agent—including tool execution loops, streaming output, and handling "thinking" blocks—is defined in the base class. Subclasses (Researcher, Critic, Writer) only need to implement `build_chain`, `get_chain_inputs`, and `process_output`. This ensures consistent behavior across different agents while allowing for unique prompt logic and tool sets. It also integrates with a `SwarmContext` to manage session-specific data like `run_id` and `user_id`. The inclusion of `thinking_enabled` allows the system to automatically detect and handle reasoning blocks from models like DeepSeek.
