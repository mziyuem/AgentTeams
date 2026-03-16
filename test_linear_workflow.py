"""Test linear workflow with internal tree collaboration"""
import asyncio
from langgraph.agent_team import (
    LinearWorkflowManager,
    ActionParser,
    ExecutionConfig,
)


class TestAgent:
    """Test Agent"""
    def __init__(self, name: str):
        self.name = name
        self.call_count = 0

    async def ainvoke(self, state: dict) -> str:
        self.call_count += 1
        iteration = state.get("iteration", 0)
        caller_request = state.get("caller_request", None)
        my_last_output = state.get("my_last_output", None)
        subtask_results = state.get("subtask_results", [])
        workflow_output = state.get("workflow_output", None)

        print(f"\n[{self.name}] Call #{self.call_count}, Iteration {iteration}")
        if workflow_output:
            print(f"  Workflow output: {workflow_output[:50]}...")
        if caller_request:
            print(f"  Caller request: {caller_request[:50]}...")
        if subtask_results:
            print(f"  Subtask results: {len(subtask_results)} items")

        # Stage 1: Writer
        if self.name == "Writer":
            if not subtask_results:
                print("  Action: Creating outline and calling Reviewer")
                return "Outline v1.0\n\nACTION: @Reviewer"
            else:
                feedback = subtask_results[0].get("output", "")
                if "Approved" in feedback:
                    print("  Action: Reviewer approved, completing")
                    return "Final Outline v2.0\n\nTASK_COMPLETED"
                else:
                    print(f"  Action: Revising based on feedback: {feedback[:30]}...")
                    return "Outline v2.0 (revised)\n\nACTION: @Reviewer"

        # Stage 2: Editor (receives final outline from Writer)
        elif self.name == "Editor":
            if workflow_output:
                print(f"  Received from Writer: {workflow_output[:30]}...")
            print("  Action: Editing complete")
            return "Edited version\n\nTASK_COMPLETED"

        # Internal collaborator: Reviewer (subtask)
        elif self.name == "Reviewer":
            if caller_request:
                if "v1.0" in caller_request:
                    print("  Action: Needs revision (returning feedback)")
                    # Subtask cannot @Writer, just return feedback
                    return "Needs revision: please improve X, Y, Z\n\nTASK_COMPLETED"
                else:
                    print("  Action: Approved (returning feedback)")
                    return "Approved! Looks good.\n\nTASK_COMPLETED"

        return "TASK_COMPLETED"


async def main():
    print("Testing Linear Workflow with Internal Tree Collaboration")
    print("="*70)

    agent_registry = {
        "Writer": TestAgent("Writer"),
        "Editor": TestAgent("Editor"),
        "Reviewer": TestAgent("Reviewer"),
    }

    workflow_manager = LinearWorkflowManager(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=10, timeout=60.0),
        max_concurrent_tasks=5
    )

    # Linear workflow: Writer -> Editor
    # Writer can @Reviewer internally (tree collaboration)
    result = await workflow_manager.execute_workflow(
        workflow_stages=["Writer", "Editor"],
        initial_state={"project": "Test"},
        timeout=60.0
    )

    print(f"\n{'='*70}")
    print(f"Result: {result.get('status')}")
    print(f"Writer calls: {agent_registry['Writer'].call_count}")
    print(f"Editor calls: {agent_registry['Editor'].call_count}")
    print(f"Reviewer calls: {agent_registry['Reviewer'].call_count}")
    print(f"{'='*70}")

    # Expected:
    # - Writer: 3 calls (create v1.0, revise to v2.0, complete)
    # - Reviewer: 2 calls (reject v1.0, approve v2.0)
    # - Editor: 1 call (edit final outline)


if __name__ == "__main__":
    asyncio.run(main())
