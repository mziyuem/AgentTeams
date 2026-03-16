"""Test memory passing fix"""
import asyncio
from langgraph.agent_team import (
    AsyncTaskTreeScheduler,
    ActionParser,
    ExecutionConfig,
)


class TestAgent:
    """Test Agent"""
    def __init__(self, name: str):
        self.name = name

    async def ainvoke(self, state: dict) -> str:
        iteration = state.get("iteration", 0)
        caller_request = state.get("caller_request", None)
        my_last_output = state.get("my_last_output", None)
        subtask_results = state.get("subtask_results", [])

        print(f"\n{'='*60}")
        print(f"[{self.name}] Iteration {iteration + 1} (iteration={iteration})")
        print(f"{'='*60}")

        if caller_request:
            print(f"Received caller request: {caller_request[:100]}...")

        if my_last_output:
            print(f"My last output: {my_last_output[:100]}...")

        if subtask_results:
            print(f"Received {len(subtask_results)} subtask results")
            for result in subtask_results:
                agent_name = result.get("agent_name", "unknown")
                print(f"  - {agent_name}: {str(result.get('output', ''))[:50]}...")

        # Simulate behavior
        if self.name == "Writer":
            print(f"DEBUG: iteration={iteration}, has_subtask_results={len(subtask_results) > 0}")
            if iteration == 0 or (iteration == 1 and not subtask_results):
                output = "This is my novel outline with worldview, characters, etc..."
                print(f"\nOutput: {output}")
                print("\nACTION: @Reviewer")
                return output + "\n\nACTION: @Reviewer"
            elif subtask_results:
                print("\nReceived reviewer feedback, completing task")
                return "TASK_COMPLETED"
            else:
                print("\nWaiting for reviewer feedback...")
                return "CONTINUE"

        elif self.name == "Reviewer":
            if caller_request:
                output = f"I received the writer's outline! Review: needs improvement..."
                print(f"\nOutput: {output}")
                return output + "\n\nTASK_COMPLETED"
            else:
                return "ERROR: Did not receive writer's outline!\n\nTASK_COMPLETED"


async def main():
    print("Testing memory fix")
    print("="*70)

    # Create agents
    agent_registry = {
        "Writer": TestAgent("Writer"),
        "Reviewer": TestAgent("Reviewer"),
    }

    # Create scheduler
    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=5, timeout=30.0),
        max_concurrent_tasks=5
    )

    # Create root task
    root_task = scheduler.create_root_task(
        agent_name="Writer",
        instruction="Create outline",
        initial_state={"project": "Test Project"},
        max_depth=10,
        timeout=30.0
    )

    # Execute
    result = await scheduler.execute_task_iterative(root_task)

    print(f"\n{'='*70}")
    print(f"Result: {result.get('status')}")
    print(f"{'='*70}")


if __name__ == "__main__":
    asyncio.run(main())
