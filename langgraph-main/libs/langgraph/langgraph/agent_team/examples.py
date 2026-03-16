"""
Example usage and integration tests for the Agent Team Runtime.

Demonstrates:
- Basic agent setup
- Task tree execution
- Dynamic agent calls
- Error handling
- Monitoring integration
"""

import asyncio
from typing import Any, Dict

from langgraph.agent_team import (
    ActionParser,
    ActionType,
    AsyncTaskTreeScheduler,
    CircuitBreaker,
    ErrorHandler,
    ExecutionConfig,
    MonitoringSystem,
    ResourceManager,
    RetryManager,
    StateManager,
)


# Example agents
class SimpleAgent:
    """Simple agent for testing."""

    def __init__(self, name: str):
        self.name = name

    async def ainvoke(self, state: Dict[str, Any]) -> str:
        """Async invoke method."""
        iteration = state.get("iteration", 0)

        if iteration >= 3:
            return "TASK_COMPLETED\nRESULT: {\"status\": \"done\"}"

        return f"Agent {self.name} working... iteration {iteration}"


class CollaborativeAgent:
    """Agent that calls other agents."""

    def __init__(self, name: str):
        self.name = name

    async def ainvoke(self, state: Dict[str, Any]) -> str:
        """Async invoke with agent calls."""
        iteration = state.get("iteration", 0)

        if iteration == 0:
            return """
ACTION: @helper
INSTRUCTION: Help me with subtask
CONTEXT: {"task": "analyze"}
"""
        elif iteration == 1:
            # Check subtask results
            subtask_results = state.get("subtask_results", [])
            if subtask_results:
                return "TASK_COMPLETED\nRESULT: {\"status\": \"done with help\"}"
            return "Waiting for helper..."
        else:
            return "TASK_COMPLETED"


async def example_basic_execution():
    """Example: Basic task execution."""
    print("\n=== Example 1: Basic Task Execution ===\n")

    # Setup
    parser = ActionParser()
    agent_registry = {
        "worker": SimpleAgent("worker")
    }

    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=parser,
        executor_config=ExecutionConfig(max_iterations=10)
    )

    # Create and execute task
    root_task = scheduler.create_root_task(
        agent_name="worker",
        instruction="Complete the task",
        initial_state={"data": "test"}
    )

    result = await scheduler.execute_task_iterative(root_task)

    print(f"Result: {result}")
    print(f"Metrics: {scheduler.get_metrics()}")


async def example_collaborative_execution():
    """Example: Collaborative agent execution."""
    print("\n=== Example 2: Collaborative Execution ===\n")

    # Setup
    parser = ActionParser()
    agent_registry = {
        "coordinator": CollaborativeAgent("coordinator"),
        "helper": SimpleAgent("helper")
    }

    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=parser,
        executor_config=ExecutionConfig(max_iterations=10)
    )

    # Create and execute task
    root_task = scheduler.create_root_task(
        agent_name="coordinator",
        instruction="Coordinate the task",
        initial_state={}
    )

    result = await scheduler.execute_task_iterative(root_task)

    print(f"Result: {result}")
    print(f"Task Tree: {scheduler.get_task_tree_dict()}")
    print(f"Metrics: {scheduler.get_metrics()}")


async def example_with_monitoring():
    """Example: Execution with monitoring."""
    print("\n=== Example 3: With Monitoring ===\n")

    # Setup monitoring
    monitoring = MonitoringSystem(namespace="example")

    # Setup
    parser = ActionParser()
    agent_registry = {
        "worker": SimpleAgent("worker")
    }

    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=parser,
        enable_monitoring=True
    )

    # Record metrics
    monitoring.record_task_start("task1", "worker")

    # Execute
    root_task = scheduler.create_root_task(
        agent_name="worker",
        instruction="Complete the task"
    )

    result = await scheduler.execute_task_iterative(root_task)

    # Record completion
    if root_task.duration:
        monitoring.record_task_complete(
            "task1",
            "worker",
            root_task.duration,
            root_task.iteration_count
        )

    print(f"Result: {result}")
    print(f"Metrics Summary: {monitoring.get_metrics_summary()}")


async def example_with_error_handling():
    """Example: Error handling and retry."""
    print("\n=== Example 4: Error Handling ===\n")

    # Setup error handler
    error_handler = ErrorHandler(enable_auto_recovery=True)

    # Setup retry manager
    retry_manager = RetryManager()

    # Setup circuit breaker
    circuit_breaker = CircuitBreaker(name="test_circuit")

    async def failing_operation():
        """Operation that might fail."""
        import random
        if random.random() < 0.3:  # 30% failure rate
            raise ConnectionError("Simulated failure")
        return "Success"

    # Execute with retry and circuit breaker
    try:
        result = await retry_manager.execute_with_retry(
            lambda: circuit_breaker.call(failing_operation)
        )
        print(f"Operation result: {result}")
    except Exception as e:
        error_record = await error_handler.handle_error(e)
        print(f"Error handled: {error_record.category.value}")

    print(f"Retry stats: {retry_manager.get_stats()}")
    print(f"Circuit breaker stats: {circuit_breaker.get_stats()}")
    print(f"Error summary: {error_handler.get_error_summary()}")


async def example_with_state_management():
    """Example: State management with transactions."""
    print("\n=== Example 5: State Management ===\n")

    # Setup state manager
    state_manager = StateManager(
        initial_state={"counter": 0},
        enable_versioning=True
    )

    # Update state
    await state_manager.set("counter", 1)
    await state_manager.update({"name": "test", "status": "active"})

    print(f"Current state: {await state_manager.get_all()}")

    # Transaction example
    try:
        async with state_manager.transaction() as txn:
            await state_manager.set("counter", 2)
            await state_manager.set("temp", "value")
            # Simulate error
            # raise ValueError("Rollback test")
            await txn.commit()
    except Exception as e:
        print(f"Transaction error: {e}")

    print(f"State after transaction: {await state_manager.get_all()}")
    print(f"State stats: {state_manager.get_stats()}")

    # Version history
    history = await state_manager.get_version_history(limit=5)
    print(f"Version history: {len(history)} versions")


async def example_with_resource_management():
    """Example: Resource management."""
    print("\n=== Example 6: Resource Management ===\n")

    # Setup resource manager
    resource_manager = ResourceManager(
        max_memory_mb=100,
        default_ttl=60.0,
        enable_auto_cleanup=True
    )

    await resource_manager.start()

    # Acquire resources
    await resource_manager.acquire(
        resource_id="res1",
        resource_type="data",
        data={"large": "data" * 100},
        ttl=30.0
    )

    await resource_manager.acquire(
        resource_id="res2",
        resource_type="connection",
        data={"conn": "pool"},
        ttl=60.0
    )

    print(f"Resource stats: {resource_manager.get_stats()}")

    # Get resource
    resource = await resource_manager.get("res1")
    if resource:
        print(f"Resource res1: type={resource.resource_type}, age={resource.age:.2f}s")

    # Cleanup
    await resource_manager.stop()


async def main():
    """Run all examples."""
    print("=" * 60)
    print("Agent Team Runtime - Examples")
    print("=" * 60)

    await example_basic_execution()
    await example_collaborative_execution()
    await example_with_monitoring()
    await example_with_error_handling()
    await example_with_state_management()
    await example_with_resource_management()

    print("\n" + "=" * 60)
    print("All examples completed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
