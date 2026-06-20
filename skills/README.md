# Skills

Specialized capabilities packaged as invocable prompts that augment agent behavior.
Skills are loaded on-demand via the `load_skill` tool — agents activate them contextually
rather than loading everything upfront.

## Creating a Skill

1. Create a directory under `skills/` with your skill slug:

```
skills/my_skill/
└── skill.yaml
```

2. Define `skill.yaml`:

```yaml
name: my_skill
description: One-line description of what this skill does
tags: [relevant, search, terms]
prompt: |
  You are now operating in MY_SKILL mode.

  ## Capabilities
  - Capability one
  - Capability two

  ## Guidelines
  - Guideline one
  - Guideline two

  ## Output Format
  Describe expected output format here.
tools: []  # Optional: tool names this skill makes available
```

## Fields

| Field | Required | Description |
|-------|----------|-------------|
| `name` | yes | Unique skill identifier (snake_case) |
| `description` | yes | Short description for discovery and relevance matching |
| `tags` | no | Search tags for skill discovery |
| `prompt` | yes | The specialized prompt injected into agent context |
| `tools` | no | Tool names this skill registers when activated |

## How Skills Work

1. Agent receives a task
2. Agent invokes `load_skill(skill_name="research")` tool
3. Skill prompt is injected into agent's working context
4. Agent operates with the specialized capabilities

## Hierarchical Skills

Skills can reference sub-skills for organized knowledge:

```yaml
name: data_science
description: Data science specialization
tags: [data, ml, statistics]
sub_skills: [pandas_expert, visualization, statistics]
prompt: |
  You have access to data science sub-skills...
```

## Configuration

In `agentflow.yaml`, assign default skills to agents:

```yaml
agents:
  researcher:
    skills: [research, analysis]
  synthesizer:
    skills: [summarization]
```
