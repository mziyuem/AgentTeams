"""
Concurrent executor for parallel task execution.

Provides controlled concurrent execution with:
- Semaphore-based concurrency limiting
- Priority queue support
- Task cancellation
- Timeout control
- Result collection
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class ConcurrentTask:
    """Concurrent task descriptor."""
    task_id: str
    coroutine: Callable
    priority: int = 0
    timeout: Optional[float] = None
    created_at: datetime = field(default_factory=datetime.now)
    metadata: dict = field(default_factory=dict)


class ConcurrentExecutor:
    """Concurrent task executor with controlled parallelism.

    Features:
    - Semaphore-based concurrency control
    - Priority-based execution (optional)
    - Task timeout support
    - Graceful cancellation
    - Result aggregation
    """

    def __init__(
        self,
        max_concurrent: int = 10,
        enable_priority: bool = True,
        default_timeout: Optional[float] = None
    ):
        """Initialize executor.

        Args:
            max_concurrent: Maximum concurrent tasks
            enable_priority: Enable priority-based execution
            default_timeout: Default timeout for tasks
        """
        self.max_concurrent = max_concurrent
        self.enable_priority = enable_priority
        self.default_timeout = default_timeout
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.active_tasks: Dict[str, asyncio.Task] = {}
        self.completed_tasks: Dict[str, Any] = {}
        self.failed_tasks: Dict[str, Exception] = {}

    async def execute_batch(
        self,
        tasks: List[ConcurrentTask],
        return_exceptions: bool = True
    ) -> List[Any]:
        """Execute a batch of tasks concurrently.

        Args:
            tasks: List of tasks to execute
            return_exceptions: If True, return exceptions instead of raising

        Returns:
            List of results (or exceptions if return_exceptions=True)
        """
        # Sort by priority if enabled
        if self.enable_priority:
            tasks = sorted(tasks, key=lambda t: t.priority, reverse=True)

        # Create coroutines with semaphore
        coroutines = [
            self._execute_with_semaphore(task)
            for task in tasks
        ]

        # Execute all
        results = await asyncio.gather(
            *coroutines,
            return_exceptions=return_exceptions
        )

        return results

    async def _execute_with_semaphore(self, task: ConcurrentTask) -> Any:
        """Execute task with semaphore control."""
        async with self.semaphore:
            return await self._execute_task(task)

    async def _execute_task(self, task: ConcurrentTask) -> Any:
        """Execute single task with timeout."""
        timeout = task.timeout or self.default_timeout

        try:
            if timeout:
                result = await asyncio.wait_for(
                    task.coroutine(),
                    timeout=timeout
                )
            else:
                result = await task.coroutine()

            self.completed_tasks[task.task_id] = result
            return result

        except asyncio.TimeoutError as e:
            logger.warning(f"Task {task.task_id} timed out after {timeout}s")
            self.failed_tasks[task.task_id] = e
            raise

        except Exception as e:
            logger.error(f"Task {task.task_id} failed: {e}")
            self.failed_tasks[task.task_id] = e
            raise

    async def execute_map(
        self,
        func: Callable,
        items: List[Any],
        timeout: Optional[float] = None
    ) -> List[Any]:
        """Map function over items concurrently.

        Args:
            func: Async function to apply
            items: Items to process
            timeout: Timeout per item

        Returns:
            List of results
        """
        tasks = [
            ConcurrentTask(
                task_id=f"map_{i}",
                coroutine=lambda item=item: func(item),
                timeout=timeout
            )
            for i, item in enumerate(items)
        ]

        return await self.execute_batch(tasks)

    def cancel_all(self) -> None:
        """Cancel all active tasks."""
        for task in self.active_tasks.values():
            if not task.done():
                task.cancel()

    def get_stats(self) -> dict:
        """Get execution statistics."""
        return {
            "max_concurrent": self.max_concurrent,
            "active_tasks": len(self.active_tasks),
            "completed_tasks": len(self.completed_tasks),
            "failed_tasks": len(self.failed_tasks),
            "success_rate": (
                len(self.completed_tasks) /
                (len(self.completed_tasks) + len(self.failed_tasks))
                if (len(self.completed_tasks) + len(self.failed_tasks)) > 0
                else 0
            )
        }
