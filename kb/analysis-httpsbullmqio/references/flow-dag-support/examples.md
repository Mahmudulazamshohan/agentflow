# Flow (DAG Support) — Examples

> Part of: BullMQ: High-Performance Distributed Task Processing with Redis

```javascript
// Path: src/workflow.js
// Purpose: Demonstrates a simple flow where two tasks must finish before a final one starts.
const { Flow } = require('bullmq');

// Logic for defining the graph structure
const flowDefinition = {
  parent: 'final-step',
  children: ['step-1', 'step-2']
};
```
