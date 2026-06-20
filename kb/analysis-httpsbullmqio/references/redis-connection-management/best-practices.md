# Redis Connection Management — Best Practices

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

<best-practice id="pool-sizing">**Tune maxConnections.** For large clusters, increase `maxConnections` to ensure that your workers aren't waiting for an available connection from the pool.<best-practice>
<gotcha id="single-connection-block">**Don't share connections.** Sharing a single non-pooled connection between different worker instances or high-frequency tasks can lead to 'head-of-line blocking'.</gotcha>
