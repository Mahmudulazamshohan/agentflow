# Proactive Monitoring & Events

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

## Description

BullMQ provides a robust Pub/Sub-based system for real-time monitoring. Instead of polling a database to see if a job has finished, BullMQ emits events (e.g., 'completed', 'failed', 'progress'). This allows developers to build real-time dashboards or notification systems that react instantly to changes in the queue's state without impacting the performance of the workers.

## How It Works Internally

The system utilizes Redis Pub/Sub channels. When a worker updates a job's progress or completes a task, it publishes a message to a specific channel associated with that job or queue. Listeners (which can be separate processes) subscribe to these channels. This decoupled architecture ensures that the 'monitoring' logic does not share the same execution thread as the 'worker' logic, allowing for high-frequency updates without slowing down the actual processing of data.

## Use Cases

1. **Real-time Dashboards**: Showing users the progress of their file upload/processing.
2. **Alerting Systems**: Triggering Slack or PagerDuty alerts immediately upon a job failure.

## Related Features

Job Lifecycle & State Machine — Events are triggered by transitions in the state machine.
