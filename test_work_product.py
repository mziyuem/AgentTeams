"""Test work_product mechanism"""
import asyncio
import sys
sys.path.insert(0, 'langgraph-main/libs/langgraph')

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
        workflow_output = state.get("workflow_output", None)
        caller_request = state.get("caller_request", None)
        subtask_results = state.get("subtask_results", [])

        print(f"\n[{self.name}] Call #{self.call_count}, Iteration {iteration}")
        if workflow_output:
            print(f"  Received workflow_output: {workflow_output[:80]}...")
        if caller_request:
            print(f"  Received caller_request: {caller_request[:80]}...")
        if subtask_results:
            print(f"  Received subtask_results: {len(subtask_results)} items")

        # Stage 1: Writer (root_workflow=True)
        if self.name == "Writer":
            if not subtask_results:
                # First time: create outline and mark as WORK_PRODUCT
                print("  Action: Creating outline v1.0 and calling Reviewer")
                return """WORK_PRODUCT: Outline v1.0 - This is the initial outline

ACTION: @Reviewer"""
            else:
                feedback = subtask_results[0].get("output", "")
                if "Approved" in feedback:
                    print("  Action: Reviewer approved, completing")
                    return """WORK_PRODUCT: Outline v2.0 - This is the final outline after revision

TASK_COMPLETED"""
                else:
                    print(f"  Action: Revising based on feedback")
                    return """WORK_PRODUCT: Outline v2.0 - This is the revised outline

ACTION: @Reviewer"""

        # Stage 2: Editor (root_workflow=True, receives work_product from Writer)
        elif self.name == "Editor":
            if workflow_output:
                if "Outline v2.0" in workflow_output:
                    print(f"  SUCCESS: Received correct work_product from Writer!")
                    print(f"  Content: {workflow_output[:80]}...")
                else:
                    print(f"  ERROR: Received wrong content: {workflow_output[:80]}...")
            else:
                print(f"  ERROR: No workflow_output received!")
            print("  Action: Editing complete")
            return "Edited version\n\nTASK_COMPLETED"

        # Internal collaborator: Reviewer (subtask, root_workflow=False)
        elif self.name == "Reviewer":
            if caller_request:
                if "v1.0" in caller_request:
                    print("  Action: Needs revision (returning feedback)")
                    return "Needs revision: please improve X, Y, Z\n\nTASK_COMPLETED"
                else:
                    print("  Action: Approved (returning feedback)")
                    return "Approved! Looks good.\n\nTASK_COMPLETED"

        return "TASK_COMPLETED"


async def main():
    print("Testing WORK_PRODUCT Mechanism")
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

    result = await workflow_manager.execute_workflow(
        workflow_stages=["Writer", "Editor"],
        initial_state={"project": "Test"},
        timeout=60.0
    )

    print(f"\n{'='*70}")
    print(f"Result status: {result.get('status')}")
    print(f"Final output: {result.get('final_output', 'None')[:100]}...")
    print(f"\nWriter calls: {agent_registry['Writer'].call_count}")
    print(f"Editor calls: {agent_registry['Editor'].call_count}")
    print(f"Reviewer calls: {agent_registry['Reviewer'].call_count}")
    print(f"{'='*70}")

    # Verify expectations
    assert result.get('status') == 'completed', "Workflow should complete"
    assert agent_registry['Writer'].call_count == 3, "Writer should be called 3 times"
    assert agent_registry['Reviewer'].call_count == 2, "Reviewer should be called 2 times"
    assert agent_registry['Editor'].call_count == 1, "Editor should be called 1 time"
    
    print("\nAll tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
