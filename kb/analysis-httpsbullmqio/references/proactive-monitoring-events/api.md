# Proactive Monitoring & Events — API & Configuration

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

## API Reference

```typescript
class QueueEvents {}
job.updateProgress(value: number);
```

## Configuration

maxListeners (number) — Maximum number of listeners allowed per event.
active_jobs_timeout (number) — Timeout to detect if a worker has crashed while holding an active job.
