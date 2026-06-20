# Flow (DAG Support) — API & Configuration

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

## API Reference

```typescript
class Flow(name: string, ...)
```

## Configuration

flow (object) — Definition of the DAG structure.
parentDependencies (array) — List of IDs that must complete before a parent proceeds.
