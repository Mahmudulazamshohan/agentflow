# Proactive Monitoring & Events — Examples

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

```javascript
// Path: src/monitor.js
// Purpose: Demonstrates listening for completion events.
const { QueueEvents } = require('bullmq');

const queueEvents = new QueueEvents('email-queue');

queueEvents.on('completed', ({ jobId }) => {
  console.log(`Job ${jobId} finished successfully.`);
});
```
