"""Test multi-round dialogue between agents"""
import asyncio
from langgraph.agent_team import (
    AsyncTaskTreeScheduler,
    ActionParser,
    ExecutionConfig,
)


class TestAgent:
    """Test Agent for multi-round dialogue"""
    def __init__(self, name: str):
        self.name = name
        self.call_count = 0

    async def ainvoke(self, state: dict) -> str:
        self.call_count += 1
        iteration = state.get("iteration", 0)
        caller_request = state.get("caller_request", None)
        my_last_output = state.get("my_last_output", None)
        subtask_results = state.get("subtask_results", [])

        print(f"\n{'='*60}")
        print(f"[{self.name}] Call #{self.call_count}, Iteration {iteration}")
        print(f"{'='*60}")

        if caller_request:
            print(f"Caller request: {caller_request[:100]}...")
        if my_last_output:
            print(f"My last output: {my_last_output[:100]}...")
        if subtask_results:
            print(f"Subtask results: {len(subtask_results)} items")

        # Writer logic
        if self.name == "Writer":
            if self.call_count == 1:
                # First time: create outline
                output = "Here is my outline v1.0"
                print(f"Output: {output}")
                print("ACTION: @Reviewer")
                return output + "\n\nACTION: @Reviewer"
            elif subtask_results:
                # Received feedback
                feedback = subtask_results[0].get("output", "")
                if "needs revision" in feedback:
                    # Revise and send back to reviewer
                    output = "Here is my outline v2.0 (revised)"
                    print(f"Output: {output}")
                    print("ACTION: @Reviewer (send back for re-review)")
                    return output + "\n\nACTION: @Reviewer"
                else:
                    # Approved, complete
                    print("Reviewer approved! Task complete.")
                    return "TASK_COMPLETED"

        # Reviewer logic
        elif self.name == "Reviewer":
            if caller_request:
                if "v1.0" in caller_request:
                    # First version needs revision
                    output = "Review: needs revision. Please improve."
                    print(f"Output: {output}")
                    print("ACTION: @Writer (send back for revision)")
                    return output + "\n\nACTION: @Writer"
                elif "v2.0" in caller_request:
                    # Second version is good
                    output = "Review: approved!"
                    print(f"Output: {output}")
                    print("TASK_COMPLETED")
                    return output + "\n\nTASK_COMPLETED"

        return "ERROR: unexpected state"


async def main():
    print("Testing Multi-Round Dialogue")
    print("="*70)

    agent_registry = {
        "Writer": TestAgent("Writer"),
        "Reviewer": TestAgent("Reviewer"),
    }

    scheduler = AsyncTaskTreeScheduler(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=10, timeout=60.0),
        max_concurrent_tasks=5
    )

    root_task = scheduler.create_root_task(
        agent_name="Writer",
        instruction="Create outline",
        initial_state={},
        max_depth=10,
        timeout=60.0
    )

    result = await scheduler.execute_task_iterative(root_task)

    print(f"\n{'='*70}")
    print(f"Result: {result.get('status')}")
    print(f"Writer calls: {agent_registry['Writer'].call_count}")
    print(f"Reviewer calls: {agent_registry['Reviewer'].call_count}")
    print(f"{'='*70}")


if __name__ == "__main__":
    asyncio.run(main())
