# Extending Agentflow

Keep [project-knowledge-base.md](project-knowledge-base.md) updated when adding or changing extension behavior.

## Adding a New Agent

1. Create `src/agents/my_agent.py`:

```python
from typing import Any

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable

from src.agents.base import Agent, AgentContext, AgentOutput
from src.registry import register_agent

@register_agent("my-agent")
class MyAgent(Agent):
    name = "my-agent"

    def build_chain(self) -> Runnable[dict[str, Any], Any]:
        prompt = ChatPromptTemplate.from_messages([
            ("system", self.build_system_message()),
            ("human", "{prompt_text}"),
        ])
        return prompt | self._llm | StrOutputParser()

    def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]:
        return {"prompt_text": f"Do something with: {context['topic']}"}

    def process_output(self, output: Any, context: AgentContext) -> AgentOutput:
        return AgentOutput(my_result=str(output))
```

2. Import it in `src/pipeline/builder.py` alongside the built-in agents, or declare it as a plugin so `discover_plugins()` can import it.

3. Wire a LangGraph node in `src/pipeline/nodes.py` and connect it in `src/pipeline/builder.py`. The current builder does not read a `pipeline.stages` YAML key.

## Packaging a Third-Party Agent

Declare the `agentflow.agents` entry point in your package's `pyproject.toml`:

```toml
[project.entry-points."agentflow.agents"]
translator = "agentflow_translator.agent:TranslatorAgent"
```

Agentflow discovers and loads all registered entry points at startup via `discover_plugins()`.

See `examples/agentflow-translator-agent/` for a working skeleton.

Plugin discovery only registers the agent class. A registered plugin agent will not execute until the pipeline builder creates and connects a node for it.

## Adding a New Provider

Extend `get_llm()` in `src/llm.py`:

```python
# In src/llm.py — add a new elif branch:
elif config.provider == "my-backend":
    from my_langchain_backend import ChatMyBackend
    llm = ChatMyBackend(model=config.model.name, ...)
```

Set in config:

```yaml
provider: my-backend
```

The key requirement is that the new provider returns a `BaseChatModel` instance from `langchain-core`.

## Adding a Custom Output Template

1. Create `src/templates/my_template.md.j2` (or anywhere on disk):

```jinja
{# required_context: title, topic, sections #}
# {{ title }}
Topic: {{ topic }}
{% for section in sections %}
## {{ section.title }}
{{ section.content }}
{% endfor %}
```

2. Set in config:

```yaml
output:
  template: my_template.md.j2
```

The Writer will render this template instead of the default.
