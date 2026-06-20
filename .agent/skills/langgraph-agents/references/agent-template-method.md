# Agent Template Method Pattern

## The Agent ABC

All agents in Agentflow extend a single `Agent` abstract base class that uses the **template method pattern**. The `run()` method orchestrates the flow; subclasses implement three hooks.

```python
class Agent(ABC):
    name: str = "agent"
    MAX_TOOL_ITERATIONS: int = 10

    def __init__(self, llm: BaseChatModel, config: SwarmConfig,
                 skill_guidance: str = "", tools: list[BaseTool] | None = None):
        self._llm = llm
        self._config = config
        self._skill_guidance = skill_guidance
        self._tools = tools or []
        self._agent_cfg = config.agents.get(self.name)
```

## The Three Hooks

### 1. `build_chain()` → `Runnable`

Returns an LCEL chain. Typical pattern: `prompt | llm | parser`

```python
def build_chain(self) -> Runnable[dict[str, Any], Any]:
    prompt = ChatPromptTemplate.from_messages([
        ("system", self.build_system_message()),
        ("human", "{prompt_text}"),
    ])
    return prompt | self._llm | StrOutputParser()
```

**For structured output (Critic only):**

```python
def build_chain(self) -> Runnable:
    prompt = ChatPromptTemplate.from_messages([...])
    return prompt | self._llm.with_structured_output(Schema)
```

### 2. `get_chain_inputs(context)` → `dict`

Extracts the input dictionary from `AgentContext`. Uses Jinja2 templates:

```python
def get_chain_inputs(self, context: AgentContext) -> dict[str, Any]:
    from jinja2 import Template
    rendered = Template(_PROMPT_TEXT).render(topic=context["topic"])
    return {"prompt_text": rendered}
```

### 3. `process_output(raw, context)` → `AgentOutput`

Wraps the raw chain output in an `AgentOutput` typed dict:

```python
def process_output(self, output: Any, context: AgentContext) -> AgentOutput:
    return AgentOutput(
        research_notes=ResearchNotes(topic=str(context["topic"]), content=str(output))
    )
```

## The `run()` Template Method — DO NOT OVERRIDE

```python
async def run(self, context: AgentContext) -> AgentOutput:
    # 1. Build inputs
    inputs = self.get_chain_inputs(context)

    # 2. Route: tool-calling or chain-based
    if self._tools:
        raw = await self._run_with_tools(context)
    else:
        # Stream from LLM, emit thinking events, accumulate content
        chain = self._build_prompt_chain()
        # ... streaming logic ...
        raw = accumulated_content

    # 3. Process output
    agent_output = self.process_output(raw, context)
    self.validate_output(agent_output)
    return agent_output
```

### Why Not Override `run()`?

- It handles **streaming** (emitting thinking events for UI)
- It handles **tool calling** (multi-iteration tool loop)
- It handles **error reporting** (EventBus emissions)
- It handles **duration tracking** (performance observability)
- It handles **<think> tag stripping** (reasoning model compatibility)

## Optional Hooks

### `build_system_message()` → `str`

Builds the system prompt with optional skill injection:

```python
def build_system_message(self) -> str:
    base = f"You are the {self.name} agent in a knowledge-base generation swarm."
    if self._agent_cfg.system_prompt_append:
        base += f"\n\n{self._agent_cfg.system_prompt_append}"
    if self._skill_guidance:
        base += f"\n\n{self._skill_guidance}"
    return base
```

### `validate_output(output)` → `None`

Optional validation hook. Raise `ValueError` if output is invalid:

```python
def validate_output(self, output: AgentOutput) -> None:
    kb = output.get("knowledge_base")
    if kb and len(kb.sections) != 6:
        raise ValueError(f"Expected 6 sections, got {len(kb.sections)}")
```

### `_build_prompt_chain()` → `Runnable`

Override to return `prompt | llm` (without parser) for custom streaming:

```python
def _build_prompt_chain(self) -> Runnable:
    # Return chain without final parser for streaming
    prompt = ChatPromptTemplate.from_messages([...])
    return prompt | self._llm
```

## LCEL Chain Composition

### Basic Chain

```python
prompt | llm | StrOutputParser()
# ChatPromptTemplate → BaseChatModel → str
```

### With Structured Output

```python
prompt | llm.with_structured_output(PydanticSchema)
# ChatPromptTemplate → BaseChatModel → PydanticSchema instance
```

### Chain Steps Decomposition

The `run()` method decomposes the chain for streaming:

```python
steps = list(getattr(chain, "steps", [chain]))
prompt_step = steps[0]        # ChatPromptTemplate
parser_steps = steps[1:]       # [StrOutputParser, ...]

# Resolve prompt → messages
prompt_value = prompt_step.invoke(inputs)
messages = prompt_value.to_messages()

# Stream from LLM
async for chunk in self._llm.astream(messages):
    content_parts.append(str(chunk.content))

# Apply parser steps after accumulation
accumulated = "".join(content_parts)
for ps in parser_steps:
    accumulated = ps.invoke(accumulated)
```

## Concrete Agent Examples

### Researcher (Simple Text Output)

```python
@register_agent("researcher")
class Researcher(Agent):
    name = "researcher"

    def build_chain(self):
        prompt = ChatPromptTemplate.from_messages([
            ("system", self.build_system_message()),
            ("human", "{prompt_text}"),
        ])
        return prompt | self._llm | StrOutputParser()

    def get_chain_inputs(self, context):
        rendered = Template(PROMPT).render(topic=context["topic"])
        return {"prompt_text": rendered}

    def process_output(self, output, context):
        return AgentOutput(
            research_notes=ResearchNotes(topic=context["topic"], content=str(output))
        )
```

### Critic (JSON Extraction with Fallback)

```python
@register_agent("critic")
class Critic(Agent):
    name = "critic"

    def build_chain(self):
        prompt = ChatPromptTemplate.from_messages([
            ("system", self.build_system_message()),
            ("human", "{prompt_text}"),
        ])
        return prompt | self._llm | StrOutputParser()

    def get_chain_inputs(self, context):
        draft = context["synthesis_draft"]
        rendered = Template(PROMPT).render(
            topic=context["topic"],
            draft_content=draft.content,
            threshold=self._config.critic.threshold,
        )
        return {"prompt_text": rendered}

    def process_output(self, output, context):
        data = _extract_json(str(output))  # robust JSON extraction
        score = max(0.0, min(1.0, float(data.get("score", 0.0))))
        report = CriticReport(
            score=score,
            issues=data.get("issues", []),
            rationale=str(data.get("rationale", "")),
            threshold=self._config.critic.threshold,
        )
        return AgentOutput(critic_report=report)
```

### Writer (JSON → Pydantic with Think-Tag Stripping)

```python
@register_agent("writer")
class Writer(Agent):
    name = "writer"

    def process_output(self, output, context):
        raw = str(output).strip()
        # Strip <think>...</think> blocks (Qwen3, DeepSeek)
        text = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
        # Strip markdown code fences
        if text.startswith("```"):
            lines = text.splitlines()
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        # Extract JSON
        json_match = re.search(r"\{[\s\S]*\}", text)
        if json_match:
            text = json_match.group(0)
        data = json.loads(text)
        sections = [KnowledgeSection(title=s["title"], content=s["content"]) for s in data["sections"]]
        return AgentOutput(knowledge_base=KnowledgeBase(
            topic=context["topic"], title=data.get("title", context["topic"]),
            sections=sections, model=self._config.model.name,
        ))
```

## Creating a New Agent — Checklist

1. Create `src/agents/<name>.py`
2. Implement `Agent` ABC (`build_chain`, `get_chain_inputs`, `process_output`)
3. Decorate with `@register_agent("<name>")`
4. Add import in `src/pipeline/builder.py`
5. Add `AgentConfig` entry in `AgentsConfig` if it needs named config
6. Add prompt template `src/prompts/<name>.j2`
7. Add field to `SwarmState` if agent produces new data
8. Add node factory in `src/pipeline/nodes.py`
9. Wire node into `src/pipeline/builder.py::build()`
10. Write unit test using `make_llm` or `make_structured_llm` fixture
