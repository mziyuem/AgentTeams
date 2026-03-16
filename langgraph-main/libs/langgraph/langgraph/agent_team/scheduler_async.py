"""
Async task tree scheduler with iterative execution.

Implements iterative (non-recursive) task tree execution to avoid
stack overflow and support unlimited nesting depth.

Key features:
- Iterative execution using explicit stack
- Depth limiting with configurable max depth
- Concurrent subtask execution
- Timeout control
- State management
- Metrics collection
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Callable, Dict, List, Optional, Set
from uuid import uuid4

from langgraph.agent_team.executor_async import (
    AsyncAgentLoopExecutor,
    ExecutionConfig,
)
from langgraph.agent_team.parser import ActionParser
from langgraph.agent_team.protocol import (
    AgentAction,
    CircularDependencyError,
    MaxDepthExceededError,
    TaskNode,
    TaskStatus,
    TaskTimeoutError,
)


class AsyncTaskTreeScheduler:
    """Async task tree scheduler with iterative execution.

    Uses an explicit stack to avoid recursion limits and support
    unlimited task nesting (with configurable depth protection).
    """

    def __init__(
        self,
        agent_registry: Dict[str, Callable],
        parser: ActionParser,
        executor_config: Optional[ExecutionConfig] = None,
        max_concurrent_tasks: int = 10,
        enable_monitoring: bool = True
    ):
        """Initialize scheduler.

        Args:
            agent_registry: Map of agent names to agent callables
            parser: Action parser
            executor_config: Execution configuration
            max_concurrent_tasks: Max concurrent task execution
            enable_monitoring: Enable metrics collection
        """
        self.agent_registry = agent_registry
        self.parser = parser
        self.executor_config = executor_config or ExecutionConfig()
        self.max_concurrent_tasks = max_concurrent_tasks
        self.enable_monitoring = enable_monitoring

        # Task management
        self.task_tree: Optional[TaskNode] = None
        self.active_tasks: Set[str] = set()
        self.completed_tasks: Dict[str, TaskNode] = {}

        # Concurrency control
        self.semaphore = asyncio.Semaphore(max_concurrent_tasks)
        self.task_locks: Dict[str, asyncio.Lock] = {}

        # Metrics
        self.metrics = {
            "total_tasks": 0,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "timeout_tasks": 0,
            "total_iterations": 0,
            "max_depth_reached": 0,
        }

    def create_root_task(
        self,
        agent_name: str,
        instruction: str,
        initial_state: Optional[dict] = None,
        max_depth: int = 50,
        timeout: float = 300.0
    ) -> TaskNode:
        """Create root task.

        Args:
            agent_name: Name of the agent to execute
            instruction: Task instruction
            initial_state: Initial state
            max_depth: Maximum nesting depth
            timeout: Task timeout in seconds

        Returns:
            Created root task node

        Raises:
            ValueError: If agent not found in registry
        """
        agent = self.agent_registry.get(agent_name)
        if not agent:
            raise ValueError(f"Agent '{agent_name}' not found in registry")

        task = TaskNode(
            task_id=str(uuid4()),
            agent_name=agent_name,
            agent=agent,
            instruction=instruction,
            state=initial_state or {},
            context={},
            max_depth=max_depth,
            timeout=timeout,
            is_root_workflow=True  # Root task is part of main workflow
        )

        self.task_tree = task
        self.metrics["total_tasks"] += 1
        return task

    def spawn_subtask(
        self,
        parent: TaskNode,
        agent_name: str,
        instruction: str,
        context: Optional[dict] = None
    ) -> TaskNode:
        """Create subtask.

        Args:
            parent: Parent task node
            agent_name: Name of the agent to execute
            instruction: Task instruction
            context: Execution context

        Returns:
            Created subtask node

        Raises:
            MaxDepthExceededError: If max depth exceeded
            ValueError: If agent not found
            CircularDependencyError: If circular call detected
        """
        # Check depth limit
        if parent.is_depth_exceeded:
            raise MaxDepthExceededError(
                f"Maximum depth {parent.max_depth} exceeded at task {parent.task_id}"
            )

        # Check for circular dependency
        if self._has_circular_dependency(parent, agent_name):
            raise CircularDependencyError(
                f"Circular dependency detected: {agent_name} in path {parent.path}"
            )

        agent = self.agent_registry.get(agent_name)
        if not agent:
            raise ValueError(f"Agent '{agent_name}' not found in registry")

        # Inherit parent state but add caller's request
        child_state = parent.state.copy()

        # Add parent's latest output as caller_request (what the caller asked for)
        if hasattr(parent, 'last_output') and parent.last_output:
            child_state["caller_request"] = parent.last_output

        child = TaskNode(
            task_id=f"{parent.task_id}.{len(parent.children) + 1}",
            agent_name=agent_name,
            agent=agent,
            instruction=instruction,
            parent=parent,
            state=child_state,  # Inherit parent state with conversation history
            context=context or {},
            max_depth=parent.max_depth,
            timeout=parent.timeout,
            is_root_workflow=False  # Subtasks are NOT part of main workflow
        )

        parent.children.append(child)
        self.metrics["total_tasks"] += 1
        self.metrics["max_depth_reached"] = max(
            self.metrics["max_depth_reached"],
            child.depth
        )

        return child

    def _has_circular_dependency(self, parent: TaskNode, agent_name: str) -> bool:
        """Check for circular agent calls in the path.

        Only considers RUNNING tasks as circular dependency.
        Completed tasks can be called again (for multi-round dialogue).
        """
        node = parent
        while node:
            # Only check running/waiting tasks, not completed ones
            if node.agent_name == agent_name and node.status in [TaskStatus.RUNNING, TaskStatus.WAITING_SUBTASK]:
                return True
            node = node.parent
        return False

    async def execute_task_iterative(self, root: TaskNode) -> dict:
        """Execute task tree iteratively (non-recursive).

        Uses explicit stack to avoid recursion limits.

        Args:
            root: Root task to execute

        Returns:
            Execution result
        """
        # Stack: (task, phase)
        # Phases: "execute", "wait_children", "finalize"
        stack: List[tuple[TaskNode, str]] = [(root, "execute")]

        while stack:
            task, phase = stack.pop()

            # DEBUG
            import sys
            print(f"[STACK-DEBUG] Pop: task={task.agent_name}, phase={phase}, stack_size={len(stack)}", file=sys.stderr)

            if phase == "execute":
                # Start task execution
                task.status = TaskStatus.RUNNING
                task.started_at = datetime.now()
                self.active_tasks.add(task.task_id)

                # Increment total invocation count
                task.total_invocation_count += 1

                # Update state with total invocation count
                task.state["total_invocation_count"] = task.total_invocation_count

                try:
                    # Execute agent loop
                    result = await self._execute_agent_loop(task)

                    if result["status"] == "completed":
                        # Task completed successfully
                        task.status = TaskStatus.COMPLETED
                        task.result = result
                        print(f"[STACK-DEBUG] Pushing finalize for {task.agent_name}", file=sys.stderr)
                        stack.append((task, "finalize"))

                    elif result["status"] == "call_agent":
                        # Need to spawn subtask
                        action: AgentAction = result["action"]

                        try:
                            # DEBUG
                            import sys
                            print(f"[DEBUG] call_agent: task={task.agent_name}, is_root_workflow={task.is_root_workflow}, target={action.target_agent}", file=sys.stderr)

                            # Only root_workflow tasks can create subtasks
                            if not task.is_root_workflow:
                                print(f"[DEBUG] Non-root task {task.agent_name} tried to call {action.target_agent}", file=sys.stderr)
                                print(f"[DEBUG] Subtasks can only TASK_COMPLETED. Treating as completion.", file=sys.stderr)
                                # Treat this as task completion
                                task.status = TaskStatus.COMPLETED
                                task.result = {
                                    "status": "completed",
                                    "result": task.last_output if hasattr(task, 'last_output') else None,
                                    "iterations": result.get("iterations", 0)
                                }
                                stack.append((task, "finalize"))
                                continue

                            # Create subtask (only root_workflow tasks reach here)
                            child = self.spawn_subtask(
                                parent=task,
                                agent_name=action.target_agent,
                                instruction=action.instruction,
                                context=action.context
                            )

                            print(f"[DEBUG] Created child task: {child.task_id}", file=sys.stderr)

                            # Update parent status
                            task.status = TaskStatus.WAITING_SUBTASK

                            # Push parent back (wait for children)
                            stack.append((task, "wait_children"))
                            # Push child (execute)
                            stack.append((child, "execute"))
                            print(f"[DEBUG] Pushed wait_children and child execute to stack", file=sys.stderr)

                        except (MaxDepthExceededError, CircularDependencyError, ValueError) as e:
                            # Subtask creation failed
                            task.status = TaskStatus.FAILED
                            task.error = e
                            task.result = {
                                "status": "failed",
                                "reason": str(e),
                                "iterations": result.get("iterations", 0)
                            }
                            stack.append((task, "finalize"))

                    else:
                        # Failed or timeout
                        task.status = TaskStatus.FAILED if result["status"] == "failed" else TaskStatus.TIMEOUT
                        task.result = result
                        stack.append((task, "finalize"))

                except Exception as e:
                    task.status = TaskStatus.FAILED
                    task.error = e
                    task.result = {
                        "status": "failed",
                        "reason": f"Exception: {str(e)}",
                        "iterations": task.iteration_count
                    }
                    stack.append((task, "finalize"))

            elif phase == "wait_children":
                # Children completed, collect results
                async with task.lock:
                    # DEBUG: Check all children status
                    import sys
                    for child in task.children:
                        print(f"[DEBUG] Child {child.agent_name} status: {child.status}, result: {child.result}", file=sys.stderr)

                    # Only collect the LATEST child result (for multi-round dialogue)
                    # The latest child is the last one in the children list
                    if task.children:
                        latest_child = task.children[-1]
                        if latest_child.status == TaskStatus.COMPLETED:
                            print(f"[DEBUG] Collecting latest result from {latest_child.agent_name}", file=sys.stderr)
                            output = latest_child.last_output if hasattr(latest_child, 'last_output') else latest_child.result.get("result", latest_child.result)
                            child_results = [{
                                "agent_name": latest_child.agent_name,
                                "output": output,
                                "full_result": latest_child.result
                            }]

                            # If child updated work_product, sync it to parent state
                            if hasattr(latest_child, 'work_product') and latest_child.work_product:
                                task.state["work_product"] = latest_child.work_product
                                task.work_product = latest_child.work_product
                                print(f"[DEBUG] Synced work_product from child: {len(latest_child.work_product)} chars", file=sys.stderr)
                        else:
                            child_results = []
                    else:
                        child_results = []

                    # DEBUG
                    print(f"[DEBUG] Collected {len(child_results)} child results (latest only)", file=sys.stderr)

                    # Update state with latest subtask result
                    task.state = {
                        **task.state,
                        "subtask_results": child_results,
                        "my_last_output": task.last_output if hasattr(task, 'last_output') else None,
                        "has_received_subtask_results": True
                    }

                    # Resume parent execution with updated state
                    task.status = TaskStatus.RUNNING

                # Continue parent execution with subtask results
                stack.append((task, "execute"))

            elif phase == "finalize":
                # Finalize task
                task.completed_at = datetime.now()
                self.active_tasks.discard(task.task_id)
                self.completed_tasks[task.task_id] = task

                # Update metrics
                if task.status == TaskStatus.COMPLETED:
                    self.metrics["completed_tasks"] += 1
                elif task.status == TaskStatus.FAILED:
                    self.metrics["failed_tasks"] += 1
                elif task.status == TaskStatus.TIMEOUT:
                    self.metrics["timeout_tasks"] += 1

        return root.result

    async def _execute_agent_loop(self, task: TaskNode) -> dict:
        """Execute agent polling loop with timeout."""
        executor = AsyncAgentLoopExecutor(
            agent=task.agent,
            parser=self.parser,
            config=self.executor_config
        )

        try:
            result = await asyncio.wait_for(
                executor.execute(
                    state=task.state,
                    context=task.context
                ),
                timeout=task.timeout
            )

            task.iteration_count = result.get("iterations", 0)
            self.metrics["total_iterations"] += task.iteration_count
            
            # Store the raw output from executor for conversation history
            if hasattr(executor, 'last_raw_output'):
                task.last_output = executor.last_raw_output
            else:
                task.last_output = result.get("result", str(result))
            
            # Sync work_product from state to task (for linear workflow)
            if 'work_product' in task.state:
                task.work_product = task.state['work_product']

            return result

        except asyncio.TimeoutError:
            self.metrics["timeout_tasks"] += 1
            return {
                "status": "timeout",
                "reason": f"Task timeout after {task.timeout}s",
                "task_id": task.task_id,
                "iterations": task.iteration_count
            }

    async def execute_parallel_subtasks(
        self,
        parent: TaskNode,
        actions: List[AgentAction]
    ) -> List[dict]:
        """Execute multiple subtasks in parallel.

        Args:
            parent: Parent task
            actions: List of agent call actions

        Returns:
            List of execution results
        """
        # Create subtasks
        subtasks = []
        for action in actions:
            try:
                subtask = self.spawn_subtask(
                    parent=parent,
                    agent_name=action.target_agent,
                    instruction=action.instruction,
                    context=action.context
                )
                subtasks.append(subtask)
            except Exception as e:
                # Skip failed subtask creation
                subtasks.append(None)

        # Execute with semaphore
        async def execute_with_semaphore(task: Optional[TaskNode]):
            if task is None:
                return {"status": "failed", "reason": "Subtask creation failed"}

            async with self.semaphore:
                return await self.execute_task_iterative(task)

        results = await asyncio.gather(
            *[execute_with_semaphore(task) for task in subtasks],
            return_exceptions=True
        )

        return results

    def get_metrics(self) -> dict:
        """Get execution metrics."""
        return {
            **self.metrics,
            "active_tasks": len(self.active_tasks),
            "success_rate": (
                self.metrics["completed_tasks"] / self.metrics["total_tasks"]
                if self.metrics["total_tasks"] > 0 else 0
            )
        }

    def get_task_tree_dict(self) -> Optional[dict]:
        """Get task tree as dictionary."""
        if not self.task_tree:
            return None

        def node_to_dict(node: TaskNode) -> dict:
            return {
                **node.to_dict(),
                "children": [node_to_dict(child) for child in node.children]
            }

        return node_to_dict(self.task_tree)
