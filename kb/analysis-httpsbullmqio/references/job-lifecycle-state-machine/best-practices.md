# Job Lifecycle & State Machine — Best Practices

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

<best-practice id="retry-strategy">**Use exponential backoff.** To prevent overwhelming downstream services during a failure spike, always use the 'exponential' type for your backoff configuration.<br>\nExample: `backoff: { type: 'exponential', delay: 1000 }`</best-practice>
<gotcha id="thundering-herd">**Avoid low-delay retries.** High retry counts with very short delays can cause a 'thundering herd' effect where your system crashes immediately after a recovery.</gotcha>
