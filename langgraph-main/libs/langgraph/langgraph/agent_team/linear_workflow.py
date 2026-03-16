"""
Linear Workflow Manager for sequential agent collaboration.

Manages a linear workflow where each stage can have internal tree-based collaboration.
"""

from typing import List, Dict, Any, Optional
from langgraph.agent_team.scheduler_async import AsyncTaskTreeScheduler
from langgraph.agent_team.parser import ActionParser
from langgraph.agent_team.executor_async import ExecutionConfig


class LinearWorkflowManager:
    """Manages linear workflow with internal tree collaboration at each stage.

    Workflow: Agent1 -> Agent2 -> Agent3 -> ...

    Each stage:
    - Agent can @others for internal collaboration (tree structure)
    - Only when Agent outputs TASK_COMPLETED, move to next stage
    - Pass final result (not conversation history) to next stage
    """

    def __init__(
        self,
        agent_registry: Dict[str, Any],
        parser: ActionParser,
        executor_config: Optional[ExecutionConfig] = None,
        max_concurrent_tasks: int = 10
    ):
        self.agent_registry = agent_registry
        self.parser = parser
        self.executor_config = executor_config or ExecutionConfig()
        self.max_concurrent_tasks = max_concurrent_tasks

    async def execute_workflow(
        self,
        workflow_stages: List[str],
        initial_state: Dict[str, Any],
        timeout: float = 3600.0
    ) -> Dict[str, Any]:
        """Execute linear workflow.

        Args:
            workflow_stages: List of agent names in order
            initial_state: Initial state for the workflow
            timeout: Total workflow timeout

        Returns:
            Final workflow result
        """
        # Maintain the total task result (the actual work product being refined)
        total_result = None

        # Track the last stage's output for context
        last_stage_output = None

        for stage_idx, agent_name in enumerate(workflow_stages):
            print(f"\n{'='*70}")
            print(f"Stage {stage_idx + 1}/{len(workflow_stages)}: {agent_name}")
            print(f"{'='*70}")

            # Prepare state for this stage
            stage_state = initial_state.copy()

            # Pass the current total_result (the work product being refined)
            if total_result:
                stage_state["total_result"] = total_result
                print(f"[Passing to {agent_name}] total_result: {len(total_result)} chars")

            # Pass the last stage's output for context
            if last_stage_output:
                stage_state["workflow_output"] = last_stage_output
                print(f"[Passing to {agent_name}] last_stage_output: {len(last_stage_output)} chars")

            # Create scheduler for this stage
            scheduler = AsyncTaskTreeScheduler(
                agent_registry=self.agent_registry,
                parser=self.parser,
                executor_config=self.executor_config,
                max_concurrent_tasks=self.max_concurrent_tasks
            )

            # Create root task (all linear stages are root_workflow=True)
            root_task = scheduler.create_root_task(
                agent_name=agent_name,
                instruction=f"Stage {stage_idx + 1}: {agent_name}",
                initial_state=stage_state,
                max_depth=20,
                timeout=timeout
            )

            # Execute this stage
            stage_result = await scheduler.execute_task_iterative(root_task)

            if stage_result.get("status") != "completed":
                print(f"\n[ERROR] Stage {agent_name} failed: {stage_result.get('reason')}")
                return {
                    "status": "failed",
                    "failed_stage": agent_name,
                    "reason": stage_result.get("reason"),
                    "stage_index": stage_idx
                }

            # Update last_stage_output
            if hasattr(root_task, 'last_output') and root_task.last_output:
                last_stage_output = root_task.last_output
                print(f"[Stage {agent_name}] last_output: {len(last_stage_output)} chars")

            # Update total_result ONLY if this stage produced a work_product
            # (Stages that only provide feedback won't update total_result)
            if hasattr(root_task, 'work_product') and root_task.work_product:
                total_result = root_task.work_product
                print(f"[Stage {agent_name}] Updated total_result: {len(total_result)} chars")
            else:
                print(f"[Stage {agent_name}] No work_product, total_result unchanged")

        return {
            "status": "completed",
            "final_output": total_result if total_result else last_stage_output
        }
