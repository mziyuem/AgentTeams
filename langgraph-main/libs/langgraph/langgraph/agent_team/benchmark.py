#!/usr/bin/env python3
"""
Benchmark script for Agent Team Runtime performance testing.

Tests various scenarios:
- Simple sequential execution
- Single-level nesting
- Deep nesting
- Parallel execution
"""

import asyncio
import time
from typing import List
import statistics

from langgraph.agent_team import (
    AsyncTaskTreeScheduler,
    ActionParser,
    ExecutionConfig,
    MonitoringSystem,
)


class BenchmarkAgent:
    """Agent for benchmarking."""

    def __init__(self, name: str, iterations: int = 3):
        self.name = name
        self.iterations = iterations

    async def ainvoke(self, state):
        iteration = state.get("iteration", 0)

        # Simulate some work
        await asyncio.sleep(0.01)

        if iteration >= self.iterations:
            return "TASK_COMPLETED"
        return f"Working... {iteration}"


class NestingAgent:
    """Agent that creates nested calls."""

    def __init__(self, name: str, depth: int = 0, max_depth: int = 3):
        self.name = name
        self.depth = depth
        self.max_depth = max_depth

    async def ainvoke(self, state):
        iteration = state.get("iteration", 0)

        if iteration == 0 and self.depth < self.max_depth:
            # Call child agent
            return f"""
ACTION: @agent_{self.depth + 1}
INSTRUCTION: Process at depth {self.depth + 1}
CONTEXT: {{"depth": {self.depth + 1}}}
"""
        elif iteration == 1:
            # Check for subtask results
            subtask_results = state.get("subtask_results", [])
            if subtask_results or self.depth >= self.max_depth:
                return "TASK_COMPLETED"

        return "Waiting..."


async def benchmark_simple_sequential(num_tasks: int = 100):
    """Benchmark simple sequential execution."""
    print(f"\n=== Benchmark: Simple Sequential ({num_tasks} tasks) ===")

    agent_registry = {
        f"agent_{i}": BenchmarkAgent(f"agent_{i}", iterations=2)
        for i in range(num_tasks)
    }

    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=10)
    )

    start_time = time.time()

    # Execute tasks sequentially
    for i in range(num_tasks):
        root_task = scheduler.create_root_task(
            agent_name=f"agent_{i}",
            instruction=f"Task {i}"
        )
        await scheduler.execute_task_iterative(root_task)

    elapsed = time.time() - start_time
    throughput = num_tasks / elapsed

    metrics = scheduler.get_metrics()

    print(f"Elapsed: {elapsed:.2f}s")
    print(f"Throughput: {throughput:.2f} tasks/s")
    print(f"Success rate: {metrics['success_rate']:.2%}")
    print(f"Total iterations: {metrics['total_iterations']}")

    return {
        "scenario": "simple_sequential",
        "num_tasks": num_tasks,
        "elapsed": elapsed,
        "throughput": throughput,
        "success_rate": metrics['success_rate']
    }


async def benchmark_single_nesting(num_tasks: int = 100):
    """Benchmark single-level nesting."""
    print(f"\n=== Benchmark: Single-level Nesting ({num_tasks} tasks) ===")

    # Create parent and child agents
    agent_registry = {}
    for i in range(num_tasks):
        agent_registry[f"parent_{i}"] = NestingAgent(f"parent_{i}", depth=0, max_depth=1)
        agent_registry[f"agent_1"] = BenchmarkAgent("agent_1", iterations=2)

    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=10)
    )

    start_time = time.time()

    # Execute tasks
    for i in range(num_tasks):
        root_task = scheduler.create_root_task(
            agent_name=f"parent_{i}",
            instruction=f"Task {i}"
        )
        await scheduler.execute_task_iterative(root_task)

    elapsed = time.time() - start_time
    throughput = num_tasks / elapsed

    metrics = scheduler.get_metrics()

    print(f"Elapsed: {elapsed:.2f}s")
    print(f"Throughput: {throughput:.2f} tasks/s")
    print(f"Success rate: {metrics['success_rate']:.2%}")
    print(f"Max depth: {metrics['max_depth_reached']}")

    return {
        "scenario": "single_nesting",
        "num_tasks": num_tasks,
        "elapsed": elapsed,
        "throughput": throughput,
        "success_rate": metrics['success_rate']
    }


async def benchmark_deep_nesting(num_tasks: int = 50, depth: int = 5):
    """Benchmark deep nesting."""
    print(f"\n=== Benchmark: Deep Nesting ({num_tasks} tasks, depth={depth}) ===")

    # Create agents for each depth level
    agent_registry = {}
    for i in range(num_tasks):
        for d in range(depth + 1):
            if d == depth:
                agent_registry[f"agent_{d}"] = BenchmarkAgent(f"agent_{d}", iterations=1)
            else:
                agent_registry[f"parent_{i}_d{d}"] = NestingAgent(
                    f"parent_{i}_d{d}",
                    depth=d,
                    max_depth=depth
                )

    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=20)
    )

    start_time = time.time()

    # Execute tasks
    for i in range(num_tasks):
        root_task = scheduler.create_root_task(
            agent_name=f"parent_{i}_d0",
            instruction=f"Task {i}",
            max_depth=depth + 5
        )
        await scheduler.execute_task_iterative(root_task)

    elapsed = time.time() - start_time
    throughput = num_tasks / elapsed

    metrics = scheduler.get_metrics()

    print(f"Elapsed: {elapsed:.2f}s")
    print(f"Throughput: {throughput:.2f} tasks/s")
    print(f"Success rate: {metrics['success_rate']:.2%}")
    print(f"Max depth: {metrics['max_depth_reached']}")

    return {
        "scenario": "deep_nesting",
        "num_tasks": num_tasks,
        "depth": depth,
        "elapsed": elapsed,
        "throughput": throughput,
        "success_rate": metrics['success_rate']
    }


async def benchmark_parallel_execution(num_tasks: int = 100, concurrency: int = 10):
    """Benchmark parallel execution."""
    print(f"\n=== Benchmark: Parallel Execution ({num_tasks} tasks, concurrency={concurrency}) ===")

    agent_registry = {
        f"agent_{i}": BenchmarkAgent(f"agent_{i}", iterations=2)
        for i in range(num_tasks)
    }

    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=10),
        max_concurrent_tasks=concurrency
    )

    start_time = time.time()

    # Create all tasks
    tasks = []
    for i in range(num_tasks):
        root_task = scheduler.create_root_task(
            agent_name=f"agent_{i}",
            instruction=f"Task {i}"
        )
        tasks.append(scheduler.execute_task_iterative(root_task))

    # Execute in parallel
    await asyncio.gather(*tasks)

    elapsed = time.time() - start_time
    throughput = num_tasks / elapsed

    metrics = scheduler.get_metrics()

    print(f"Elapsed: {elapsed:.2f}s")
    print(f"Throughput: {throughput:.2f} tasks/s")
    print(f"Success rate: {metrics['success_rate']:.2%}")

    return {
        "scenario": "parallel_execution",
        "num_tasks": num_tasks,
        "concurrency": concurrency,
        "elapsed": elapsed,
        "throughput": throughput,
        "success_rate": metrics['success_rate']
    }


async def main():
    """Run all benchmarks."""
    print("=" * 70)
    print("Agent Team Runtime - Performance Benchmarks")
    print("=" * 70)

    results = []

    # Run benchmarks
    results.append(await benchmark_simple_sequential(100))
    results.append(await benchmark_single_nesting(100))
    results.append(await benchmark_deep_nesting(50, depth=5))
    results.append(await benchmark_parallel_execution(100, concurrency=10))

    # Summary
    print("\n" + "=" * 70)
    print("Summary")
    print("=" * 70)

    for result in results:
        print(f"\n{result['scenario']}:")
        print(f"  Tasks: {result['num_tasks']}")
        print(f"  Elapsed: {result['elapsed']:.2f}s")
        print(f"  Throughput: {result['throughput']:.2f} tasks/s")
        print(f"  Success rate: {result['success_rate']:.2%}")

    print("\n" + "=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
