# Job Lifecycle & State Machine — Examples

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

```javascript
// Path: src/producer.js
// Purpose: Demonstrates a job with complex retry logic.
const myQueue = new Queue('tasks', { connection });
await myQueue.add('data-process', {
  id: 123
}, {
  attempts: 5,
  backoff: { type: 'exponential', delay: 2000 },
  removeOnComplete: true
});
```
