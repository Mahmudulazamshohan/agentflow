# Job Lifecycle & State Machine — API & Configuration

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

## API Reference

```typescript
Queue.add(name: string, data: any, options?: JobOptions): Promise<Job>;
Worker.process(job: Job): Promise<void>;
```

## Configuration

attempts (number, default: 0) — Maximum number of times a job should be retried.
backoff (object, default: {type: 'fixed', delay: 1000}) — Strategy for retry delays (types: 'fixed' or 'exponential').
delay (number, default: 0) — Initial wait time in milliseconds before the job is moved to active.
removeOnComplete (boolean, default: false) — Whether to remove the job from Redis after successful completion.
