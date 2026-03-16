"""
Tests for the Agent Team Runtime components.

Comprehensive test suite covering:
- Protocol and data structures
- Action parsing
- Task execution
- Error handling
- State management
- Resource management
"""

import asyncio
import pytest
from datetime import datetime

from langgraph.agent_team import (
    ActionParser,
    ActionType,
    AgentAction,
    AsyncAgentLoopExecutor,
    AsyncTaskTreeScheduler,
    CircuitBreaker,
    CircuitState,
    ErrorCategory,
    ErrorHandler,
    ExecutionConfig,
    HealthChecker,
    HealthStatus,
    MonitoringSystem,
    ResourceManager,
    RetryManager,
    RetryPolicy,
    RetryStrategy,
    StateManager,
    TaskNode,
    TaskStatus,
)


class TestActionParser:
    """Test action parser."""

    def test_parse_completion(self):
        """Test parsing completion marker."""
        parser = ActionParser()
        output = "TASK_COMPLETED\nRESULT: {\"status\": \"done\"}"
        action = parser.parse(output)

        assert action.type == ActionType.COMPLETE

    def test_parse_agent_call(self):
        """Test parsing agent call."""
        parser = ActionParser()
        output = """
ACTION: @writer
INSTRUCTION: Write a summary
CONTEXT: {"topic": "AI"}
"""
        action = parser.parse(output)

        assert action.type == ActionType.CALL_AGENT
        assert action.target_agent == "writer"
        assert "summary" in action.instruction.lower()

    def test_parse_failure(self):
        """Test parsing failure."""
        parser = ActionParser()
        output = "TASK_FAILED\nREASON: Invalid input"
        action = parser.parse(output)

        assert action.type == ActionType.FAIL
        assert "invalid" in action.reason.lower()

    def test_parse_json_format(self):
        """Test parsing JSON format."""
        parser = ActionParser()
        output = '{"action": "complete", "result": {"status": "done"}}'
        action = parser.parse(output)

        assert action.type == ActionType.COMPLETE

    def test_parse_continue_default(self):
        """Test default continue action."""
        parser = ActionParser()
        output = "Just working on it..."
        action = parser.parse(output)

        assert action.type == ActionType.CONTINUE


class TestTaskNode:
    """Test task node."""

    def test_task_node_creation(self):
        """Test creating task node."""
        task = TaskNode(
            task_id="task1",
            agent_name="agent1",
            agent=lambda x: x,
            instruction="Do something"
        )

        assert task.task_id == "task1"
        assert task.agent_name == "agent1"
        assert task.status == TaskStatus.PENDING
        assert task.depth == 0
        assert task.is_root

    def test_task_node_depth(self):
        """Test task depth calculation."""
        parent = TaskNode(
            task_id="parent",
            agent_name="agent1",
            agent=lambda x: x,
            instruction="Parent task"
        )

        child = TaskNode(
            task_id="child",
            agent_name="agent2",
            agent=lambda x: x,
            instruction="Child task",
            parent=parent
        )

        assert parent.depth == 0
        assert child.depth == 1

    def test_task_node_path(self):
        """Test task path."""
        parent = TaskNode(
            task_id="parent",
            agent_name="agent1",
            agent=lambda x: x,
            instruction="Parent"
        )

        child = TaskNode(
            task_id="child",
            agent_name="agent2",
            agent=lambda x: x,
            instruction="Child",
            parent=parent
        )

        assert parent.path == ["agent1"]
        assert child.path == ["agent1", "agent2"]


@pytest.mark.asyncio
class TestAsyncAgentLoopExecutor:
    """Test async agent loop executor."""

    async def test_execute_complete(self):
        """Test execution with completion."""
        parser = ActionParser()

        async def agent(state):
            return "TASK_COMPLETED"

        executor = AsyncAgentLoopExecutor(
            agent=agent,
            parser=parser,
            config=ExecutionConfig(max_iterations=10)
        )

        result = await executor.execute(state={})

        assert result["status"] == "completed"
        assert result["iterations"] > 0

    async def test_execute_with_iterations(self):
        """Test execution with multiple iterations."""
        parser = ActionParser()
        call_count = 0

        async def agent(state):
            nonlocal call_count
            call_count += 1
            if call_count >= 3:
                return "TASK_COMPLETED"
            return "Working..."

        executor = AsyncAgentLoopExecutor(
            agent=agent,
            parser=parser,
            config=ExecutionConfig(max_iterations=10)
        )

        result = await executor.execute(state={})

        assert result["status"] == "completed"
        assert result["iterations"] == 3

    async def test_execute_max_iterations(self):
        """Test max iterations timeout."""
        parser = ActionParser()

        async def agent(state):
            return "Working..."

        executor = AsyncAgentLoopExecutor(
            agent=agent,
            parser=parser,
            config=ExecutionConfig(max_iterations=5)
        )

        result = await executor.execute(state={})

        assert result["status"] == "timeout"
        assert result["iterations"] == 5


@pytest.mark.asyncio
class TestStateManager:
    """Test state manager."""

    async def test_get_set(self):
        """Test get and set operations."""
        manager = StateManager()

        await manager.set("key1", "value1")
        value = await manager.get("key1")

        assert value == "value1"

    async def test_update(self):
        """Test update operation."""
        manager = StateManager(initial_state={"a": 1})

        await manager.update({"b": 2, "c": 3})
        state = await manager.get_all()

        assert state == {"a": 1, "b": 2, "c": 3}

    async def test_transaction_commit(self):
        """Test transaction commit."""
        manager = StateManager(initial_state={"counter": 0})

        async with manager.transaction() as txn:
            await manager.set("counter", 1)
            await txn.commit()

        value = await manager.get("counter")
        assert value == 1

    async def test_transaction_rollback(self):
        """Test transaction rollback."""
        manager = StateManager(initial_state={"counter": 0})

        try:
            async with manager.transaction():
                await manager.set("counter", 1)
                raise ValueError("Test error")
        except ValueError:
            pass

        value = await manager.get("counter")
        assert value == 0  # Rolled back


@pytest.mark.asyncio
class TestErrorHandler:
    """Test error handler."""

    async def test_classify_error(self):
        """Test error classification."""
        handler = ErrorHandler()

        timeout_error = asyncio.TimeoutError()
        category = handler.classify_error(timeout_error)
        assert category == ErrorCategory.TRANSIENT

        value_error = ValueError("test")
        category = handler.classify_error(value_error)
        assert category == ErrorCategory.PERMANENT

    async def test_handle_error(self):
        """Test error handling."""
        handler = ErrorHandler()

        error = ValueError("Test error")
        record = await handler.handle_error(error, context={"test": True})

        assert record.error == error
        assert record.category == ErrorCategory.PERMANENT
        assert record.context["test"] is True


@pytest.mark.asyncio
class TestRetryManager:
    """Test retry manager."""

    async def test_execute_with_retry_success(self):
        """Test successful execution."""
        manager = RetryManager()
        call_count = 0

        async def func():
            nonlocal call_count
            call_count += 1
            return "success"

        result = await manager.execute_with_retry(func)

        assert result == "success"
        assert call_count == 1

    async def test_execute_with_retry_failure_then_success(self):
        """Test retry on failure."""
        manager = RetryManager()
        call_count = 0

        async def func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("Temporary failure")
            return "success"

        policy = RetryPolicy(max_attempts=5, base_delay=0.01)
        result = await manager.execute_with_retry(func, policy=policy)

        assert result == "success"
        assert call_count == 3


@pytest.mark.asyncio
class TestCircuitBreaker:
    """Test circuit breaker."""

    async def test_circuit_closed_success(self):
        """Test circuit closed with success."""
        breaker = CircuitBreaker(name="test")

        async def func():
            return "success"

        result = await breaker.call(func)

        assert result == "success"
        assert breaker.get_state() == CircuitState.CLOSED

    async def test_circuit_opens_on_failures(self):
        """Test circuit opens after failures."""
        from langgraph.agent_team.circuit_breaker import CircuitBreakerConfig

        config = CircuitBreakerConfig(failure_threshold=3)
        breaker = CircuitBreaker(name="test", config=config)

        async def failing_func():
            raise ConnectionError("Failure")

        # Trigger failures
        for _ in range(3):
            try:
                await breaker.call(failing_func)
            except ConnectionError:
                pass

        assert breaker.get_state() == CircuitState.OPEN


@pytest.mark.asyncio
class TestResourceManager:
    """Test resource manager."""

    async def test_acquire_release(self):
        """Test resource acquisition and release."""
        manager = ResourceManager(max_memory_mb=10)
        await manager.start()

        resource = await manager.acquire(
            resource_id="res1",
            resource_type="test",
            data={"test": "data"}
        )

        assert resource.resource_id == "res1"

        released = await manager.release("res1")
        assert released is True

        await manager.stop()

    async def test_resource_expiration(self):
        """Test resource TTL expiration."""
        manager = ResourceManager(default_ttl=0.1)
        await manager.start()

        await manager.acquire(
            resource_id="res1",
            resource_type="test",
            data={"test": "data"},
            ttl=0.1
        )

        # Wait for expiration
        await asyncio.sleep(0.2)

        # Trigger cleanup
        async with manager.lock:
            await manager._cleanup_expired()

        resource = await manager.get("res1")
        assert resource is None

        await manager.stop()


@pytest.mark.asyncio
class TestMonitoringSystem:
    """Test monitoring system."""

    def test_increment_counter(self):
        """Test counter increment."""
        monitoring = MonitoringSystem()

        monitoring.increment_counter("test_counter", 1.0)
        monitoring.increment_counter("test_counter", 2.0)

        assert monitoring.counters["agent_team_test_counter"] == 3.0

    def test_set_gauge(self):
        """Test gauge setting."""
        monitoring = MonitoringSystem()

        monitoring.set_gauge("test_gauge", 42.0)

        assert monitoring.gauges["agent_team_test_gauge"] == 42.0

    def test_observe_histogram(self):
        """Test histogram observation."""
        monitoring = MonitoringSystem()

        monitoring.observe_histogram("test_histogram", 1.0)
        monitoring.observe_histogram("test_histogram", 2.0)
        monitoring.observe_histogram("test_histogram", 3.0)

        assert len(monitoring.histograms["agent_team_test_histogram"]) == 3


@pytest.mark.asyncio
class TestHealthChecker:
    """Test health checker."""

    async def test_register_and_check(self):
        """Test registering and checking health."""
        checker = HealthChecker()

        def healthy_check():
            return True

        checker.register_check("component1", healthy_check)
        result = await checker.check_component("component1")

        assert result.status == HealthStatus.HEALTHY

    async def test_overall_health(self):
        """Test overall health aggregation."""
        checker = HealthChecker()

        checker.register_check("comp1", lambda: True)
        checker.register_check("comp2", lambda: True)

        overall = await checker.get_overall_health()

        assert overall.status == HealthStatus.HEALTHY


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
