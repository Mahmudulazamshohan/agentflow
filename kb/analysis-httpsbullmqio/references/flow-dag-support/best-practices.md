# Flow (DAG Support) — Best Practices

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

<best-practice id="avoid-cycles">**Validate your DAG.** Ensure there are no circular dependencies in your flow definition to prevent infinite loops or initialization errors during startup.</best-practice>
<gotcha id="complex-flow-debugging">**Monitor child failures.** A single failure in a child job will block the entire parent chain; ensure you have alerts on child jobs specifically.</gotcha>
