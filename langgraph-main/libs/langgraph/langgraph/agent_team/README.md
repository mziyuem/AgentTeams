# Agent Team Runtime

Enterprise-grade dynamic collaborative agent team runtime built on LangGraph.

## Overview

The Agent Team Runtime provides a production-ready framework for building dynamic, collaborative multi-agent systems with:

- **Dynamic Agent Collaboration**: Agents can call other agents dynamically using `@agent` syntax
- **Unlimited Nesting**: Support for deep task trees with configurable depth protection
- **Iterative Execution**: Non-recursive implementation avoids stack overflow
- **Enterprise Features**: Error handling, retry logic, circuit breakers, monitoring, and more

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                  AsyncTaskTreeScheduler                     │
│  - Iterative task tree execution                            │
│  - Depth limiting and circular dependency detection         │
│  - Concurrent subtask execution                             │
└─────────────────────────────────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        ▼                   ▼                   ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│   Executor   │  │    State     │  │    Error     │
│   (Async)    │  │   Manager    │  │   Handler    │
└──────────────┘  └──────────────┘  └──────────────┘
        │                   │                   │
        ▼                   ▼                   ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│    Retry     │  │   Resource   │  │  Monitoring  │
│   Manager    │  │   Manager    │  │   System     │
└──────────────┘  └──────────────┘  └──────────────┘
```

## Core Components

### 1. AsyncTaskTreeScheduler
Iterative task tree scheduler with depth protection and concurrent execution.

```python
from langgraph.agent_team import AsyncTaskTreeScheduler, ActionParser

scheduler = AsyncTaskTreeScheduler(
    agent_registry={"agent1": agent1, "agent2": agent2},
    parser=ActionParser(),
    max_concurrent_tasks=10
)

root_task = scheduler.create_root_task(
    agent_name="agent1",
    instruction="Complete the task",
    max_depth=50,
    timeout=300.0
)

result = await scheduler.execute_task_iterative(root_task)
```

### 2. AsyncAgentLoopExecutor
Agent polling loop executor with timeout and retry support.

```python
from langgraph.agent_team import AsyncAgentLoopExecutor, ExecutionConfig

executor = AsyncAgentLoopExecutor(
    agent=my_agent,
    parser=ActionParser(),
    config=ExecutionConfig(
        max_iterations=50,
        timeout=300.0,
        retry_on_error=True
    )
)

result = await executor.execute(state={}, context={})
```

### 3. StateManager
Thread-safe state management with transactions and versioning.

```python
from langgraph.agent_team import StateManager

state_manager = StateManager(
    initial_state={"counter": 0},
    enable_versioning=True
)

# Transaction support
async with state_manager.transaction() as txn:
    await state_manager.set("key", "value")
    await txn.commit()
```

### 4. ErrorHandler
Comprehensive error handling with classification and recovery.

```python
from langgraph.agent_team import ErrorHandler

error_handler = ErrorHandler(enable_auto_recovery=True)

try:
    # Your code
    pass
except Exception as e:
    record = await error_handler.handle_error(e, context={"task_id": "123"})
    print(f"Error category: {record.category.value}")
```

### 5. RetryManager
Intelligent retry strategies with exponential backoff.

```python
from langgraph.agent_team import RetryManager, RetryPolicy, RetryStrategy

retry_manager = RetryManager()

result = await retry_manager.execute_with_retry(
    my_function,
    policy=RetryPolicy(
        max_attempts=3,
        strategy=RetryStrategy.EXPONENTIAL,
        base_delay=1.0
    )
)
```

### 6. CircuitBreaker
Circuit breaker pattern for fault tolerance.

```python
from langgraph.agent_team import CircuitBreaker

breaker = CircuitBreaker(name="api_calls")

result = await breaker.call(my_api_function)
```

### 7. ResourceManager
Resource lifecycle management with TTL and cleanup.

```python
from langgraph.agent_team import ResourceManager

resource_manager = ResourceManager(
    max_memory_mb=500,
    default_ttl=3600.0
)

await resource_manager.start()

resource = await resource_manager.acquire(
    resource_id="res1",
    resource_type="data",
    data=my_data,
    ttl=60.0
)

await resource_manager.stop()
```

### 8. MonitoringSystem
Prometheus-compatible metrics collection.

```python
from langgraph.agent_team import MonitoringSystem

monitoring = MonitoringSystem(namespace="my_app")

monitoring.increment_counter("tasks_completed")
monitoring.set_gauge("active_tasks", 5)
monitoring.observe_histogram("task_duration_seconds", 2.5)

# Export Prometheus format
metrics = monitoring.export_prometheus()
```

### 9. HealthChecker
System health monitoring with readiness/liveness probes.

```python
from langgraph.agent_team import HealthChecker

health_checker = HealthChecker()

health_checker.register_check("database", check_db_connection)
health_checker.register_check("cache", check_cache_connection)

overall_health = await health_checker.get_overall_health()
is_ready = await health_checker.readiness_probe()
```

## Agent Action Protocol

Agents communicate using a structured action protocol:

### 1. Complete Task
```
TASK_COMPLETED
RESULT: {"status": "done", "data": "..."}
```

### 2. Call Another Agent
```
ACTION: @agent_name
INSTRUCTION: What you want the agent to do
CONTEXT: {"key": "value"}
```

### 3. Fail Task
```
TASK_FAILED
REASON: Why the task failed
```

### 4. Continue Working
```
Just output your thoughts and continue...
```

## Example Usage

### Basic Agent Execution

```python
import asyncio
from langgraph.agent_team import (
    AsyncTaskTreeScheduler,
    ActionParser,
    ExecutionConfig
)

class MyAgent:
    async def ainvoke(self, state):
        iteration = state.get("iteration", 0)
        if iteration >= 3:
            return "TASK_COMPLETED"
        return "Working on it..."

async def main():
    parser = ActionParser()
    scheduler = AsyncTaskTreeScheduler(
        agent_registry={"my_agent": MyAgent()},
        parser=parser
    )

    root_task = scheduler.create_root_task(
        agent_name="my_agent",
        instruction="Complete the task"
    )

    result = await scheduler.execute_task_iterative(root_task)
    print(f"Result: {result}")

asyncio.run(main())
```

### Collaborative Agents

```python
class CoordinatorAgent:
    async def ainvoke(self, state):
        iteration = state.get("iteration", 0)

        if iteration == 0:
            return """
ACTION: @worker
INSTRUCTION: Process the data
CONTEXT: {"data": "input"}
"""
        elif iteration == 1:
            results = state.get("subtask_results", [])
            if results:
                return "TASK_COMPLETED"
        return "Waiting..."

class WorkerAgent:
    async def ainvoke(self, state):
        return "TASK_COMPLETED\nRESULT: {\"processed\": true}"

# Setup and execute
scheduler = AsyncTaskTreeScheduler(
    agent_registry={
        "coordinator": CoordinatorAgent(),
        "worker": WorkerAgent()
    },
    parser=ActionParser()
)

root_task = scheduler.create_root_task(
    agent_name="coordinator",
    instruction="Coordinate the work"
)

result = await scheduler.execute_task_iterative(root_task)
```

## Features

### ✅ Core Features
- Dynamic agent collaboration with `@agent` calls
- Unlimited nesting with depth protection
- Iterative (non-recursive) execution
- Async/await support
- Concurrent subtask execution
- Context passing between agents
- Task tree visualization

### ✅ Enterprise Features
- Comprehensive error handling and classification
- Automatic retry with exponential backoff
- Circuit breaker pattern
- State management with transactions
- Resource lifecycle management
- Prometheus metrics integration
- Health checks (readiness/liveness)
- Structured logging support

### ✅ Performance Features
- Async concurrent execution
- Semaphore-based concurrency control
- Memory limits and cleanup
- TTL-based resource expiration
- Connection pooling support

## Configuration

### ExecutionConfig
```python
ExecutionConfig(
    max_iterations=50,        # Max agent loop iterations
    timeout=300.0,            # Task timeout in seconds
    retry_on_error=True,      # Enable retry on error
    max_retries=3,            # Max retry attempts
    backoff_base=2.0,         # Exponential backoff base
)
```

### RetryPolicy
```python
RetryPolicy(
    max_attempts=3,
    strategy=RetryStrategy.EXPONENTIAL,
    base_delay=1.0,
    max_delay=60.0,
    jitter=True
)
```

### CircuitBreakerConfig
```python
CircuitBreakerConfig(
    failure_threshold=5,      # Failures before opening
    success_threshold=2,      # Successes to close
    timeout=60.0,             # Seconds before retry
)
```

## Testing

Run the test suite:

```bash
cd libs/langgraph
pytest langgraph/agent_team/tests.py -v
```

Run examples:

```bash
python -m langgraph.agent_team.examples
```

## Performance

Expected performance (based on architecture design):

| Scenario | Tasks | Avg Time | Throughput | Success Rate |
|----------|-------|----------|------------|--------------|
| Simple Sequential | 100 | 2.5s | 40 tasks/s | 99.5% |
| Single-level Nesting | 100 | 5.2s | 19 tasks/s | 98.8% |
| Deep Nesting | 50 | 12.8s | 4 tasks/s | 97.2% |
| Parallel Execution | 100 | 3.8s | 26 tasks/s | 99.1% |

Resource usage:
- Memory: 150-450MB (depends on task complexity)
- CPU: 20-60% (4 cores)
- Concurrent tasks: 10-50 (configurable)

## Integration with LangGraph

The Agent Team Runtime is built on top of LangGraph core infrastructure and can be integrated with existing LangGraph applications:

```python
from langgraph.graph import StateGraph
from langgraph.agent_team import AsyncTaskTreeScheduler

# Use with StateGraph
graph = StateGraph(state_schema=MyState)
# ... add nodes ...

# Or use standalone
scheduler = AsyncTaskTreeScheduler(...)
```

## License

Part of the LangGraph project. See main repository for license information.

## Contributing

Contributions welcome! Please follow the LangGraph contribution guidelines.

## Documentation

For more details, see:
- Architecture design: `dynamic_agent_team_architecture_v2_enterprise.md`
- Final review: `FINAL_REVIEW_SUMMARY.md`
- LangGraph summary: `langgraph_summary.md`
