"""Test complete workflow with all fixes"""
import asyncio
import sys
sys.path.insert(0, 'langgraph-main/libs/langgraph')

from langgraph.agent_team import (
    LinearWorkflowManager,
    ActionParser,
    ExecutionConfig,
)


class TestAgent:
    """Test Agent that simulates the real workflow"""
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
            print(f"  workflow_output: {workflow_output[:60]}...")
        if caller_request:
            print(f"  caller_request: {caller_request[:60]}...")
        if subtask_results:
            print(f"  subtask_results: {len(subtask_results)} items")

        # Stage 1: Writer (root_workflow=True)
        if self.name == "Writer":
            if self.call_count == 1:
                # First call: create outline and request review
                print("  -> Creating outline v1.0, calling Reviewer1")
                return """WORK_PRODUCT: # Novel Outline v1.0
World: Cultivation world
MC: Female lead with special power
Plot: 100 chapters

ACTION: @Reviewer1"""
            
            elif self.call_count == 2:
                # After Reviewer1 feedback: revise and call Reviewer2
                print("  -> Revising to v2.0 based on Reviewer1, calling Reviewer2")
                return """WORK_PRODUCT: # Novel Outline v2.0 (revised)
World: Cultivation world with unique system
MC: Female lead with destiny-breaking power
Plot: 100 chapters with dense plot points

ACTION: @Reviewer2"""
            
            elif self.call_count == 3:
                # After Reviewer2 feedback: finalize and TASK_COMPLETED
                print("  -> Finalizing v3.0, TASK_COMPLETED")
                return """WORK_PRODUCT: # Novel Outline v3.0 (final)
World: Cultivation world with unique destiny system
MC: Female lead who can see and change fate
Plot: 100 chapters with dense plot points and emotional arcs

TASK_COMPLETED"""

        # Stage 2: Editor (root_workflow=True)
        elif self.name == "Editor":
            if workflow_output and "v3.0" in workflow_output:
                print(f"  -> SUCCESS: Received final outline v3.0")
                print(f"  -> Editing and completing")
                return "Edited and polished the outline.\n\nTASK_COMPLETED"
            else:
                print(f"  -> ERROR: Did not receive final outline!")
                return "ERROR: No outline received\n\nTASK_FAILED"

        # Subtasks (root_workflow=False)
        elif self.name == "Reviewer1":
            print("  -> Reviewing v1.0, giving feedback")
            return """Review feedback: Good start, but needs more detail on the world system.
Suggest adding unique cultivation mechanics.

TASK_COMPLETED"""

        elif self.name == "Reviewer2":
            print("  -> Reviewing v2.0, giving feedback")
            return """Review feedback: Much better! The world system is clear now.
Suggest adding more emotional depth to the MC.

TASK_COMPLETED"""

        return "TASK_COMPLETED"


async def main():
    print("="*70)
    print("Testing Complete Workflow with All Fixes")
    print("="*70)
    print("\nExpected flow:")
    print("  Stage 1 (Writer):")
    print("    1. Writer creates v1.0 -> @Reviewer1")
    print("    2. Reviewer1 gives feedback -> back to Writer")
    print("    3. Writer revises to v2.0 -> @Reviewer2")
    print("    4. Reviewer2 gives feedback -> back to Writer")
    print("    5. Writer finalizes v3.0 -> TASK_COMPLETED")
    print("  Stage 2 (Editor):")
    print("    6. Editor receives v3.0 -> edits -> TASK_COMPLETED")
    print("="*70)

    agent_registry = {
        "Writer": TestAgent("Writer"),
        "Editor": TestAgent("Editor"),
        "Reviewer1": TestAgent("Reviewer1"),
        "Reviewer2": TestAgent("Reviewer2"),
    }

    workflow_manager = LinearWorkflowManager(
        agent_registry=agent_registry,
        parser=ActionParser(),
        executor_config=ExecutionConfig(max_iterations=10, timeout=60.0),
        max_concurrent_tasks=5
    )

    result = await workflow_manager.execute_workflow(
        workflow_stages=["Writer", "Editor"],
        initial_state={"project": "Novel Outline"},
        timeout=60.0
    )

    print(f"\n{'='*70}")
    print(f"RESULT")
    print(f"{'='*70}")
    print(f"Status: {result.get('status')}")
    print(f"Final output: {result.get('final_output', 'None')[:100]}...")
    print(f"\nCall counts:")
    print(f"  Writer: {agent_registry['Writer'].call_count}")
    print(f"  Reviewer1: {agent_registry['Reviewer1'].call_count}")
    print(f"  Reviewer2: {agent_registry['Reviewer2'].call_count}")
    print(f"  Editor: {agent_registry['Editor'].call_count}")
    print(f"{'='*70}")

    # Verify
    assert result.get('status') == 'completed', "Should complete"
    assert agent_registry['Writer'].call_count == 3, "Writer should be called 3 times"
    assert agent_registry['Reviewer1'].call_count == 1, "Reviewer1 called once"
    assert agent_registry['Reviewer2'].call_count == 1, "Reviewer2 called once"
    assert agent_registry['Editor'].call_count == 1, "Editor called once"
    
    print("\n✓ All tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
