# Redis Connection Management — Examples

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

```javascript
// Path: src/config.js
// Purpose: Demonstrates a robust connection configuration.
const connection = {
  host: process.env.REDIS_HOST,
  port: parseInt(process.env.REDIS_PORT),
  maxConnections: 20 // Increased for high-concurrency environments
};
```
