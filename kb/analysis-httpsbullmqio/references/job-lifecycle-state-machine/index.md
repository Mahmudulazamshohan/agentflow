# Job Lifecycle & State Machine

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

## Description

The Job Lifecycle manages the progression of a task through various states: 'waiting', 'delayed', 'active', 'completed', and 'failed'. This state machine is the core engine of BullMQ, ensuring that every job has a deterministic path. It handles complex logic such as retries, where a job moves from 'failed' back to 'delayed' or 'waiting' based on configured policies. By providing built-in support for these transitions, it removes the need for developers to manually manage state flags in a database.

## How It Works Internally

Internally, BullMQ uses Redis sets and lists to track job states. When a job is added, it enters a 'waiting' list. A worker polling the queue uses a Lua script to atomically move the job from the 'waiting' list to an 'active' set (or a 'delayed' sorted set if a delay is specified). If a job fails, the state machine evaluates the `attempts` and `backoff` configuration; if retries remain, it calculates the next execution timestamp and moves the job into the delayed set. This transition is handled entirely within Redis via Lua to ensure that no two workers can ever claim the same job during these transitions.

## Use Cases

1. **Email Dispatch**: Ensuring that an email is sent even if the SMTP provider has a momentary hiccup.
2. **Video Transcoding**: Handling long-running tasks that might fail and need to be resumed or retried.
3. **Web Scraping**: Managing a fleet of scrapers where individual requests often fail due to network instability.

## Related Features

Redis Connection Management — Provides the underlying stability for state transitions.
