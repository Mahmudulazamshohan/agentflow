# Proactive Monitoring & Events — Best Practices

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

<best-practice id="throttle-progress">**Throttle progress updates.** If a job has thousands of sub-steps, do not update the progress for every single one; update every 10th or 100th step to avoid flooding Redis Pub/Sub.</best-practice>
<gotcha id="pubsub-persistence">**Pub/Sub is not persistent.** Remember that if a listener is disconnected when an event is fired, it will miss that specific message. Use the 'completed' state in the database for critical logic.</gotcha>
