"""Test final workflow with all fixes"""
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

        print(f"\n[{self.name}] Call #{self.call_count}, Iteration {iteration}")
        if workflow_output:
            print(f"  GOT workflow_output: {workflow_output[:80]}...")
        else:
            print(f"  NO workflow_output")

        # Stage 1: Writer
        if self.name == "Writer":
            print("  -> Creating outline and completing")
            return """WORK_PRODUCT: # Novel Outline
This is the complete outline with all details.
World setting, characters, plot, etc.

TASK_COMPLETED"""

        # Stage 2: Reviewer
        elif self.name == "Reviewer":
            if workflow_output and "Novel Outline" in workflow_output:
                print(f"  -> SUCCESS: Received outline from Writer!")
                return "Review complete. Outline looks good.\n\nTASK_COMPLETED"
            else:
                print(f"  -> ERROR: Did not receive outline!")
                return "ERROR: No outline to review\n\nTASK_FAILED"

        return "TASK_COMPLETED"


async def main():
    print("="*70)
    print("Testing Final Workflow")
    print("="*70)

    agent_registry = {
        "Writer": TestAgent("Writer"),
        "Reviewer": TestAgent("Reviewer"),
    }

    workflow_manager = LinearWorkflowManager(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=5, timeout=30.0),
        max_concurrent_tasks=5
    )

    result = await workflow_manager.execute_workflow(
        workflow_stages=["Writer", "Reviewer"],
        initial_state={"project": "Test"},
        timeout=30.0
    )

    print(f"\n{'='*70}")
    print(f"Status: {result.get('status')}")
    print(f"Writer calls: {agent_registry['Writer'].call_count}")
    print(f"Reviewer calls: {agent_registry['Reviewer'].call_count}")
    print(f"{'='*70}")

    if result.get('status') == 'completed':
        print("\nSUCCESS: Workflow completed!")
    else:
        print(f"\nFAILED: {result.get('reason')}")


if __name__ == "__main__":
    asyncio.run(main())
