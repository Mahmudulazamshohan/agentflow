# Asynchronous Event Bus — Examples

> Part of: AgentSwarm: A Scalable Multi-Agent Framework for Automated Knowledge Generation

```python
# Path: src/server/event_bus.py
# Purpose: Singleton for fire-and-forget event dispatching
class EventBus:
    def emit(self, event: str, data: Any = None) -> None:
        callbacks = self._listeners.get(event)
        if not callbacks: return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        for cb in callbacks:
            loop.create_task(self._safe_invoke(cb, event, data))
```
