# Flow (DAG Support)

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

## Description

The Flow feature allows for the creation of Directed Acyclic Graphs (DAGs) to manage complex, multi-step workflows. In many enterprise scenarios, a single 'job' is actually a series of dependent tasks (e.g., Step 1: Validate User; Step 2: Process Payment; Step 3: Send Confirmation). Flow allows you to define these dependencies so that children jobs must complete successfully before the parent job proceeds.

## How It Works Internally

Flow works by creating a dependency graph in Redis. When a 'parent' job is added as part of a flow, it remains in a 'waiting' state until all its 'children' are marked as completed. BullMQ tracks these dependencies using internal counters and sets. If a child fails, the parent remains blocked. This allows for complex branching logic where multiple parallel tasks can be executed simultaneously, but the final step only triggers once all parallel branches have successfully finished.

## Use Cases

1. **E-commerce Checkout**: Validating inventory, processing payment, and updating stock as a unified flow.
2. **Data Pipeline**: Fetching raw data, cleaning it, and then uploading to a warehouse.

## Related Features

Job Lifecycle & State Machine — Flow is built on top of the state machine logic.
