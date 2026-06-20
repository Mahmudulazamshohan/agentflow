# Redis Connection Management — API & Configuration

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

## API Reference

```typescript
// Internal class used to manage the pool
class RedisConnection {}
```

## Configuration

connection (object, default: {host: 'localhost', port: 6379}) — Connection details for the Redis instance.
maxConnections (number, default: 10) — Maximum number of connections in the pool.
persistent (boolean, default: true) — Whether to keep the connection alive.
